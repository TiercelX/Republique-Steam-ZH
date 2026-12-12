using System;
using System.Globalization;
using UnityEngine;

namespace RepubliqueSDR
{
    public sealed class RenderInputCapture : MonoBehaviour
    {
        const string Prefix = "[RepubliqueRenderCapture] ";
        const int Width = 192;
        const int Height = 108;
        Camera cameraComponent;
        Texture2D readback;
        int capturedFrame = -1;
        bool failed;

        void Awake()
        {
            cameraComponent = GetComponent<Camera>();
        }

        [ImageEffectOpaque]
        void OnRenderImage(RenderTexture source, RenderTexture destination)
        {
            try
            {
                int frame = Time.frameCount;
                if (!failed && RenderProbe.CaptureRequested && capturedFrame != frame)
                {
                    capturedFrame = frame;
                    Capture(source, frame);
                }
            }
            catch (Exception exception)
            {
                failed = true;
                Debug.LogWarning(Prefix + "capture failed: " + exception);
            }
            finally
            {
                Graphics.Blit(source, destination);
            }
        }

        void Capture(RenderTexture source, int frame)
        {
            Texture motion = RenderProbe.MotionTexture;
            Texture depth = RenderProbe.DepthTexture;
            string colorSamples = Read(source, false);
            string motionSamples = motion ? Read(motion, true) : "missing";
            var depthTarget = depth as RenderTexture;
            Debug.Log(Prefix + "frame=" + frame + " camera=" + cameraComponent.name +
                "#" + cameraComponent.GetInstanceID() + " path=" + cameraComponent.actualRenderingPath +
                " position=" + cameraComponent.transform.position.ToString("F3") +
                " rotation=" + cameraComponent.transform.rotation.ToString("F3") +
                " color=" + source.width + "x" + source.height + "/" + source.format +
                " depth=" + (depth ? depth.width + "x" + depth.height + "#" + depth.GetInstanceID() : "missing") +
                " nativeDepth=" + (depthTarget && depthTarget.GetNativeDepthBufferPtr() != IntPtr.Zero) +
                " motion=" + (motion ? motion.width + "x" + motion.height + "#" + motion.GetInstanceID() : "missing") +
                " colorSamples=" + colorSamples + " motionSamples=" + motionSamples);
        }

        string Read(Texture texture, bool motion)
        {
            if (!readback)
                readback = new Texture2D(Width, Height, TextureFormat.RGBAHalf, false, true);
            var active = RenderTexture.active;
            var scratch = RenderTexture.GetTemporary(Width, Height, 0, RenderTextureFormat.ARGBHalf, RenderTextureReadWrite.Linear);
            try
            {
                Graphics.Blit(texture, scratch);
                RenderTexture.active = scratch;
                readback.ReadPixels(new Rect(0, 0, Width, Height), 0, 0, false);
                Color[] samples = readback.GetPixels();
                float maximum = 0;
                int nonzero = 0;
                int invalid = 0;
                uint hash = 2166136261;
                foreach (Color sample in samples)
                {
                    float value = motion ? Mathf.Max(Mathf.Abs(sample.r), Mathf.Abs(sample.g)) :
                        Mathf.Max(sample.r, sample.g, sample.b);
                    if (float.IsNaN(value) || float.IsInfinity(value))
                    {
                        ++invalid;
                        continue;
                    }
                    if (value > .00001f) ++nonzero;
                    maximum = Mathf.Max(maximum, value);
                    hash = unchecked((hash ^ (uint)sample.GetHashCode()) * 16777619);
                }
                return "max:" + maximum.ToString("G6", CultureInfo.InvariantCulture) +
                    ",nonzero:" + nonzero + "/" + samples.Length + ",invalid:" + invalid +
                    ",hash:" + hash.ToString("X8");
            }
            finally
            {
                RenderTexture.active = active;
                RenderTexture.ReleaseTemporary(scratch);
            }
        }

        void OnDestroy()
        {
            if (readback) Destroy(readback);
        }
    }
}
