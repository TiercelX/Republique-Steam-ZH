using System;
using System.Collections.Generic;
using UnityEngine;

namespace RepubliqueSDR
{
    internal static class RenderProbe
    {
        const string Prefix = "[RepubliqueRenderProbe] ";
        const string ProbeFlag = "-republique-render-probe";
        const string CaptureFlag = "-republique-capture-inputs";
        static readonly DepthTextureMode Inputs = DepthTextureMode.Depth | DepthTextureMode.MotionVectors;
        static readonly int DepthId = Shader.PropertyToID("_CameraDepthTexture");
        static readonly int MotionId = Shader.PropertyToID("_CameraMotionVectorsTexture");
        static readonly Dictionary<int, string> LastSnapshot = new Dictionary<int, string>();
        static bool started;
        static bool captureInputs;
        static int captureUntil = -1;
        static int snapshotFrame = -1;

        internal static void Start()
        {
            if (started) return;
            string[] args = Environment.GetCommandLineArgs();
            if (Array.IndexOf(args, ProbeFlag) < 0) return;
            captureInputs = Array.IndexOf(args, CaptureFlag) >= 0;
            started = true;
            Debug.Log(Prefix + "engine=" + Application.unityVersion +
                " api=" + SystemInfo.graphicsDeviceType + " device=" + SystemInfo.graphicsDeviceName +
                " vendor=" + SystemInfo.graphicsDeviceVendorID + " driverApi=" + SystemInfo.graphicsDeviceVersion +
                " supportsMotionVectors=" + SystemInfo.supportsMotionVectors +
                " reversedZ=" + SystemInfo.usesReversedZBuffer + " captureInputs=" + captureInputs);
            Camera.onPreCull += Prepare;
            Camera.onPostRender += Report;
        }

        static bool IsSceneCamera(Camera camera)
        {
            return camera && camera.cameraType == CameraType.Game && !camera.orthographic &&
                (camera.cullingMask & ~(32 | 4096)) != 0 && camera.rect.width >= .8f && camera.rect.height >= .8f;
        }

        static void Prepare(Camera camera)
        {
            if (!IsSceneCamera(camera)) return;
            if (SystemInfo.supportsMotionVectors) camera.depthTextureMode |= Inputs;
            if (Input.GetKeyDown(KeyCode.F10))
            {
                snapshotFrame = Time.frameCount;
                captureUntil = snapshotFrame + 7;
            }
            if (captureInputs && (camera.name == "MainCamera" || camera.name == "VectorCam") &&
                !camera.GetComponent<RenderInputCapture>())
                camera.gameObject.AddComponent<RenderInputCapture>();
        }

        internal static bool CaptureRequested
        {
            get { return Time.frameCount >= snapshotFrame && Time.frameCount <= captureUntil; }
        }

        internal static Texture DepthTexture { get { return Shader.GetGlobalTexture(DepthId); } }
        internal static Texture MotionTexture { get { return Shader.GetGlobalTexture(MotionId); } }

        static void Report(Camera camera)
        {
            if (!IsSceneCamera(camera)) return;
            int id = camera.GetInstanceID();
            string snapshot = "camera=" + camera.name + "#" + id +
                " scene=" + camera.gameObject.scene.name + " path=" + camera.actualRenderingPath +
                " view=" + camera.pixelWidth + "x" + camera.pixelHeight +
                " target=" + Describe(camera.targetTexture) + " hdr=" + camera.allowHDR +
                " requested=" + camera.depthTextureMode + " globalDepth=" + Describe(Shader.GetGlobalTexture(DepthId)) +
                " globalMotion=" + Describe(Shader.GetGlobalTexture(MotionId));
            string prior;
            if (snapshotFrame != Time.frameCount && LastSnapshot.TryGetValue(id, out prior) && prior == snapshot) return;
            LastSnapshot[id] = snapshot;
            Debug.Log(Prefix + snapshot);
        }

        static string Describe(Texture texture)
        {
            if (!texture) return "none";
            var renderTexture = texture as RenderTexture;
            return texture.width + "x" + texture.height +
                (renderTexture ? "/" + renderTexture.format + "/msaa" + renderTexture.antiAliasing : "");
        }
    }
}
