using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using UnityEngine;

namespace RepubliqueSDR
{
    public sealed class VideoSubtitles : MonoBehaviour
    {
        internal sealed class Cue
        {
            internal double Start, End;
            internal string Text;
        }

        static readonly Dictionary<string, Cue[]> tracks = new Dictionary<string, Cue[]>(StringComparer.OrdinalIgnoreCase);
        static GUIStyle style;
        static VideoSubtitles active;
        CriManaMovieMaterial controller;
        Cue[] cues;

        // Called by the original full-screen FMV entry points. The game retains playback and completion control.
        public static void Select(Component host, Component videoController, string filename)
        {
            if (active) active.cues = null;
            try
            {
                if (!host || !videoController || string.IsNullOrEmpty(filename)) return;
                var track = Load(Path.GetFileNameWithoutExtension(filename));
                var movie = videoController as CriManaMovieMaterial;
                if (track == null || !movie || !SubtitlesEnabled(host.GetType().Assembly)) return;
                active = host.GetComponent<VideoSubtitles>() ?? host.gameObject.AddComponent<VideoSubtitles>();
                active.controller = movie;
                active.cues = track;
            }
            catch (Exception exception)
            {
                Debug.LogWarning("[RepubliqueVideoSubtitles] " + exception.Message);
            }
        }

        static bool SubtitlesEnabled(Assembly game)
        {
            var appType = game.GetType("GlobalAppController", true);
            var instance = appType.BaseType.GetProperty("Instance", BindingFlags.Public | BindingFlags.Static)
                .GetValue(null, null);
            if (instance == null) return false;
            var settings = appType.GetMethod("LoadGameOptions", Type.EmptyTypes).Invoke(instance, null);
            return settings != null && (bool)settings.GetType().GetProperty("IsSubtitlesOn").GetValue(settings, null);
        }

        internal static Cue[] Load(string name)
        {
            if (string.IsNullOrEmpty(name) || !name.StartsWith("Event_TV", StringComparison.OrdinalIgnoreCase)) return null;
            name = "Event_TV" + name.Substring(8);
            Cue[] cached;
            if (tracks.TryGetValue(name, out cached)) return cached;
            using (Stream source = typeof(VideoSubtitles).Assembly.GetManifestResourceStream(name + ".srt"))
            {
                if (source == null) return null;
                using (var reader = new StreamReader(source))
                {
                    var result = new List<Cue>();
                    string index;
                    while ((index = reader.ReadLine()) != null)
                    {
                        if (index.Length == 0) continue;
                        string[] time = reader.ReadLine().Split(new[] { " --> " }, StringSplitOptions.None);
                        string text = reader.ReadLine();
                        string line;
                        while (!string.IsNullOrEmpty(line = reader.ReadLine())) text += "\n" + line;
                        result.Add(new Cue { Start = Seconds(time[0]), End = Seconds(time[1]), Text = text });
                    }
                    tracks[name] = cached = result.ToArray();
                    return cached;
                }
            }
        }

        static double Seconds(string value)
        {
            string[] parts = value.Split(':', ',');
            return int.Parse(parts[0], CultureInfo.InvariantCulture) * 3600d +
                int.Parse(parts[1], CultureInfo.InvariantCulture) * 60d +
                int.Parse(parts[2], CultureInfo.InvariantCulture) +
                int.Parse(parts[3], CultureInfo.InvariantCulture) / 1000d;
        }

        void OnGUI()
        {
            if (active != this || cues == null || !controller || !controller.gameObject.activeInHierarchy) return;
            var player = controller.player;
            if (player == null || player.status != CriMana.Player.Status.Playing) return;
            var frame = player.frameInfo;
            if (frame == null || frame.framerateN == 0 || frame.frameNoPerFile < 0) return;
            Draw(cues, (double)frame.frameNoPerFile * frame.framerateD / frame.framerateN,
                new Rect(Screen.width * .1f, Mathf.Max(8f, Screen.height * .01f), Screen.width * .8f, Screen.height * .07f),
                Mathf.Max(14, Mathf.RoundToInt(32f * Screen.height / 1440f)));
        }

        internal static void Draw(Cue[] track, double time, Rect box, int size)
        {
            if (track == null || Event.current.type != EventType.Repaint) return;
            foreach (var cue in track)
            {
                if (time < cue.Start) break;
                if (time >= cue.End) continue;
                if (style == null)
                    style = new GUIStyle {
                        font = Font.CreateDynamicFontFromOSFont(new[] { "Microsoft YaHei", "SimHei", "Arial" }, 32),
                        alignment = TextAnchor.UpperCenter
                    };
                style.fontSize = size;
                style.normal.textColor = Color.black;
                GUI.Label(new Rect(box.x + 1, box.y + 2, box.width, box.height), cue.Text, style);
                style.normal.textColor = Color.white;
                GUI.Label(box, cue.Text, style);
                break;
            }
        }
    }
}
