using System;
using System.Collections.Generic;
using UnityEngine;

namespace RepubliqueSDR
{
    internal static class RenderProbe
    {
        const string Prefix = "[RepubliqueRenderProbe] ";
        const string ProbeFlag = "-republique-render-probe";
        static readonly DepthTextureMode Inputs = DepthTextureMode.Depth | DepthTextureMode.MotionVectors;
        static readonly int DepthId = Shader.PropertyToID("_CameraDepthTexture");
        static readonly int MotionId = Shader.PropertyToID("_CameraMotionVectorsTexture");
        static readonly Dictionary<int, string> LastSnapshot = new Dictionary<int, string>();
        static bool started;
        static int snapshotFrame = -1;

        internal static void Start()
        {
            if (started || Array.IndexOf(Environment.GetCommandLineArgs(), ProbeFlag) < 0) return;
            started = true;
            Debug.Log(Prefix + "engine=" + Application.unityVersion +
                " api=" + SystemInfo.graphicsDeviceType + " device=" + SystemInfo.graphicsDeviceName +
                " vendor=" + SystemInfo.graphicsDeviceVendorID + " driverApi=" + SystemInfo.graphicsDeviceVersion +
                " supportsMotionVectors=" + SystemInfo.supportsMotionVectors);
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
            if (Input.GetKeyDown(KeyCode.F10)) snapshotFrame = Time.frameCount;
        }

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
