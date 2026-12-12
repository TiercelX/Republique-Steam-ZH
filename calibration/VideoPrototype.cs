using System;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Video;

namespace RepubliqueSDR
{
    public sealed class VideoPrototype : MonoBehaviour
    {
        const string Prefix = "[RepubliqueVideoPrototype] ";
        const string Flag = "-republique-video-prototype";
        static VideoPrototype instance;
        VideoPlayer player;
        AudioSource output;
        bool shown;
        bool awaitingFrame;
        bool loop;
        bool loopReported;
        string clip;
        VideoSubtitles.Cue[] subtitles;
        string status = "Select a clip.";
        float deadline;

        internal static void Attach(Component controller)
        {
            if (instance || Array.IndexOf(Environment.GetCommandLineArgs(), Flag) < 0) return;
            if (SystemInfo.graphicsDeviceType != GraphicsDeviceType.Direct3D12)
            {
                Debug.LogWarning(Prefix + "Requires Direct3D12; api=" + SystemInfo.graphicsDeviceType);
                return;
            }
            try
            {
                instance = controller.gameObject.AddComponent<VideoPrototype>();
                Debug.Log(Prefix + "Ready (F11); api=" + SystemInfo.graphicsDeviceType);
            }
            catch (Exception exception)
            {
                Debug.LogWarning(Prefix + "Could not attach: " + exception);
            }
        }

        void Update()
        {
            if (Input.GetKeyDown(KeyCode.F11))
            {
                shown = !shown;
                if (!shown) CloseClip();
            }
            if (awaitingFrame && Time.realtimeSinceStartup >= deadline)
                Fail("Timed out waiting for the first frame.");
        }

        void PlayClip(string name, bool repeat, bool audio)
        {
            CloseClip();
            clip = name;
            string directory = Path.GetDirectoryName(Application.dataPath);
            string path = Path.Combine(Path.Combine(directory, "Republique-ZH-backup-20421263"), "VideoPrototype");
            string fileName = name + ".mp4";
            string enhanced = Path.Combine(Path.Combine(path, "Enhanced"), fileName);
            path = File.Exists(enhanced) ? enhanced : Path.Combine(path, fileName);
            if (!File.Exists(path))
            {
                Fail("Local video cache is missing. Run prepare-video-prototype.ps1.");
                return;
            }

            try
            {
                loop = repeat;
                loopReported = false;
                subtitles = VideoSubtitles.Load(clip);
                player = gameObject.AddComponent<VideoPlayer>();
                player.playOnAwake = false;
                player.source = VideoSource.Url;
                player.url = Path.GetFullPath(path);
                player.renderMode = VideoRenderMode.APIOnly;
                player.timeReference = VideoTimeReference.Freerun;
                player.audioOutputMode = audio ? VideoAudioOutputMode.AudioSource : VideoAudioOutputMode.None;
                player.controlledAudioTrackCount = audio ? (ushort)1 : (ushort)0;
                if (audio)
                {
                    if (!output)
                    {
                        output = gameObject.AddComponent<AudioSource>();
                        output.playOnAwake = false;
                        output.spatialBlend = 0f;
                        output.volume = .7f;
                    }
                    player.EnableAudioTrack(0, true);
                    player.SetTargetAudioSource(0, output);
                }
                player.isLooping = repeat;
                player.waitForFirstFrame = true;
                player.sendFrameReadyEvents = true;
                player.prepareCompleted += Prepared;
                player.frameReady += FrameReady;
                player.loopPointReached += Ended;
                player.errorReceived += PlaybackError;
                awaitingFrame = true;
                deadline = Time.realtimeSinceStartup + 15f;
                status = "Preparing " + clip + "...";
                Debug.Log(Prefix + clip + " opening local file bytes=" + new FileInfo(path).Length +
                    " audioOutput=" + player.audioOutputMode + " enhanced=" + (path == enhanced));
                player.Prepare();
            }
            catch (Exception exception)
            {
                Fail(exception.Message);
            }
        }

        void Prepared(VideoPlayer sender)
        {
            Debug.Log(Prefix + clip + " prepared audioTracks=" + sender.audioTrackCount);
            sender.Play();
        }

        void FrameReady(VideoPlayer sender, long frame)
        {
            if (!sender.texture) return;
            awaitingFrame = false;
            sender.sendFrameReadyEvents = false;
            status = "Playing " + clip;
            Debug.Log(Prefix + clip + " first frame=" + frame + " texture=" +
                sender.texture.width + "x" + sender.texture.height);
        }

        void Ended(VideoPlayer sender)
        {
            if (loop && loopReported) return;
            Debug.Log(Prefix + clip + (loop ? " looped" : " finished") + " frame=" + sender.frame);
            if (loop)
                loopReported = true;
            else
                status = "Finished. Select a clip to replay.";
        }

        void PlaybackError(VideoPlayer sender, string message)
        {
            Fail(message);
        }

        void Fail(string message)
        {
            status = message;
            Debug.LogWarning(Prefix + clip + " " + message);
            CloseClip();
        }

        void CloseClip()
        {
            awaitingFrame = false;
            if (!player) return;
            player.prepareCompleted -= Prepared;
            player.frameReady -= FrameReady;
            player.loopPointReached -= Ended;
            player.errorReceived -= PlaybackError;
            player.Stop();
            if (output) output.Stop();
            Destroy(player);
            player = null;
        }

        void OnDisable()
        {
            CloseClip();
        }

        void OnGUI()
        {
            if (!shown) return;
            float width = Mathf.Min(Screen.width - 32f, 864f);
            float height = Mathf.Min(Screen.height - 32f, width * .5625f + 124f);
            float x = (Screen.width - width) * .5f;
            float y = (Screen.height - height) * .5f;
            GUI.Box(new Rect(x, y, width, height), "DX12 video prototype");
            if (GUI.Button(new Rect(x + 12f, y + 28f, 160f, 28f), "Terminal preview"))
                PlayClip("AbilitySmall_Wiretap", true, false);
            if (GUI.Button(new Rect(x + 180f, y + 28f, 160f, 28f), "Story video + audio"))
                PlayClip("Event_TV02", false, true);
            if (GUI.Button(new Rect(x + width - 116f, y + 28f, 104f, 28f), "Close (F11)"))
            {
                shown = false;
                CloseClip();
                return;
            }
            GUI.Label(new Rect(x + 12f, y + 62f, width - 24f, 44f), status);
            if (player && player.texture)
            {
                var picture = new Rect(x + 12f, y + 108f, width - 24f, height - 120f);
                GUI.DrawTexture(picture, player.texture, ScaleMode.ScaleToFit, false);
                if (player.isPlaying)
                    VideoSubtitles.Draw(subtitles, player.time, new Rect(picture.x, picture.y + 12f, picture.width, 64f),
                        Mathf.Max(15, Mathf.RoundToInt(23f * Screen.height / 1440f)));
            }
        }
    }
}
