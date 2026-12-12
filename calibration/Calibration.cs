using System;
using UnityEngine;

namespace RepubliqueSDR
{
    // The persistent controller hosts input only. Scene cameras can change mid-level.
    public sealed class Calibration : MonoBehaviour
    {
        const string Key = "RepubliqueSDR.v1.";
        readonly string[] labels = { "中间调", "亮度", "对比度" };
        readonly string[] hints = {
            "先调中间调，让暗处的衣褶和墙纹刚好能辨认。",
            "再调亮度，留意灯罩和白纸上的亮部细节。",
            "最后调对比度，避免暗部糊成一团或亮部发白。"
        };
        readonly int[] values = new int[3];
        readonly int[] saved = new int[3];
        int selected, direction;
        float repeatAt;
        bool open, compare;
        Correction correction;
        Camera[] cameras = new Camera[16];
        Camera target;
        bool adjusting;
        Material material;
        Texture2D ramp;
        RenderTexture preview;
        Font font;
        GUIStyle style;
        static Calibration current;

        public static void Attach(Component controller)
        {
            RenderProbe.Start();
            VideoPrototype.Attach(controller);
            try
            {
                if (controller.GetComponent<Calibration>() != null) return;
                var owner = controller.GetComponent("CC_BrightnessContrastGamma");
                if (!owner) return;
                var shader = (Shader)owner.GetType().GetField("shader").GetValue(owner);
                if (!shader || !shader.isSupported) return;
                var panel = controller.gameObject.AddComponent<Calibration>();
                panel.material = new Material(shader);
                panel.material.hideFlags = HideFlags.HideAndDontSave;
                panel.Load();
                panel.Apply();
                Debug.Log("[RepubliqueSDR] Calibration ready (F8)");
            }
            catch (Exception e) { Debug.LogWarning("[RepubliqueSDR] " + e); }
        }

        void Load()
        {
            for (int i = 0; i < 3; ++i)
                saved[i] = values[i] = Mathf.Clamp(PlayerPrefs.GetInt(Key + i, 0), -30, 30);
        }

        void Apply()
        {
            // Same packing as CC_BrightnessContrastGamma. Zero is an exact bypass.
            adjusting = !compare && (values[0] != 0 || values[1] != 0 || values[2] != 0);
            if (correction) correction.enabled = adjusting;
            // 20 brightness steps double the gain. Keep contrast fine near black.
            material.SetVector("_BCG", new Vector4((float)Math.Pow(2, values[1] / 20.0),
                1 + .0015f * values[2], 1f / (1 + .01f * values[0]), 0));
            material.SetVector("_Coeffs", new Vector4(.5f, .5f, .5f, 1));
        }

        void Detach()
        {
            if (correction)
            {
                correction.enabled = false;
                Destroy(correction);
            }
            correction = null;
            target = null;
        }

        void LateUpdate()
        {
            if (!material || current != this || !adjusting) return;
            int count = Camera.allCamerasCount;
            if (count > cameras.Length) cameras = new Camera[count + 4];
            count = Camera.GetAllCameras(cameras);
            Camera best = null;
            for (int i = 0; i < count; ++i)
            {
                Camera c = cameras[i];
                cameras[i] = null;
                // Exclude empty compositors, UI-only layers and inset views.
                if (!c || c.orthographic || (c.cullingMask & ~(32 | 4096)) == 0 ||
                    c.rect.width < .8f || c.rect.height < .8f) continue;
                if (best && !best.targetTexture && c.targetTexture) continue;
                if (!best || (best.targetTexture && !c.targetTexture) ||
                    c.depth > best.depth) best = c;
            }
            if (best && best == target && correction) return;
            Detach();
            if (!best) return;
            target = best;
            correction = target.gameObject.AddComponent<Correction>();
            correction.effect = material;
            Debug.Log("[RepubliqueSDR] Scene camera: " + target.name + " depth=" + target.depth);
        }

        void Close(bool save)
        {
            if (save)
            {
                for (int i = 0; i < 3; ++i)
                    PlayerPrefs.SetInt(Key + i, saved[i] = values[i]);
                PlayerPrefs.Save();
            }
            else Array.Copy(saved, values, 3);
            compare = open = false;
            direction = 0;
            Apply();
        }

        void Update()
        {
            if (!material) return;
            if (current && current != this && current.isActiveAndEnabled) return;
            current = this;
            if (Input.GetKeyDown(KeyCode.F8))
            {
                if (open) Close(true);
                else { Load(); open = true; selected = 0; Apply(); }
                return;
            }
            if (!open) return;
            if (Input.GetKeyDown(KeyCode.F9)) { Close(false); return; }
            bool original = Input.GetKey(KeyCode.F7);
            if (compare != original) { compare = original; Apply(); }
            if (compare) return;
            if (Input.GetKeyDown(KeyCode.F6)) { Array.Clear(values, 0, 3); Apply(); }
            if (Input.GetKeyDown(KeyCode.UpArrow)) selected = (selected + 2) % 3;
            if (Input.GetKeyDown(KeyCode.DownArrow)) selected = (selected + 1) % 3;
            int step = (Input.GetKey(KeyCode.RightArrow) ? 1 : 0) - (Input.GetKey(KeyCode.LeftArrow) ? 1 : 0);
            float now = Time.realtimeSinceStartup;
            if (step != 0 && (step != direction || now >= repeatAt))
            {
                values[selected] = Mathf.Clamp(values[selected] + step, -30, 30);
                repeatAt = now + (step == direction ? .075f : .36f);
                Apply();
            }
            direction = step;
        }

        void PrepareUI()
        {
            if (!font) font = Font.CreateDynamicFontFromOSFont(new[] { "Microsoft YaHei", "SimHei", "Arial" }, 22);
            if (style == null) style = new GUIStyle { font = font, alignment = TextAnchor.MiddleLeft };
            if (!ramp)
            {
                // Keep the swatches in raw shader units throughout the IMGUI preview.
                byte[] data = { 176, 196, 212, 224, 234, 242, 248, 255, 0, 8, 16, 24, 32, 44, 56, 72 };
                var pixels = new Color32[data.Length];
                for (int i = 0; i < data.Length; i++)
                    pixels[i] = new Color32(data[i], data[i], data[i], 255);
                ramp = new Texture2D(8, 2, TextureFormat.RGBA32, false, true);
                ramp.filterMode = FilterMode.Point;
                ramp.SetPixels32(pixels);
                ramp.Apply(false, true);
                preview = new RenderTexture(8, 2, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.Linear);
                preview.filterMode = FilterMode.Point;
            }
        }

        static readonly Color accent = new Color(.36f, .9f, .84f);
        static readonly Color muted = new Color(.76f, .81f, .84f);
        static void Box(float x, float y, float w, float h, Color color)
        {
            GUI.color = color;
            GUI.DrawTexture(new Rect(x, y, w, h), Texture2D.whiteTexture);
        }

        void Text(int x, int y, string text, int size, Color color)
        {
            GUI.color = Color.white;
            style.normal.textColor = color;
            style.fontSize = size;
            GUI.Label(new Rect(x, y, 500, 32), text, style);
        }

        void OnGUI()
        {
            if (!open || current != this || compare || Event.current.type != EventType.Repaint) return;
            var oldColor = GUI.color;
            var oldMatrix = GUI.matrix;
            int oldDepth = GUI.depth;
            var active = RenderTexture.active;
            try
            {
                PrepareUI();
                // Even at zero, use the same blit and texture as adjacent steps.
                bool previousWrite = GL.sRGBWrite;
                try
                {
                    GL.sRGBWrite = false;
                    Graphics.Blit(ramp, preview, material);
                }
                finally
                {
                    RenderTexture.active = active;
                    GL.sRGBWrite = previousWrite;
                }
                float scale = Mathf.Min(Screen.width / 1600f, Screen.height / 900f);
                GUI.depth = -2000;
                GUI.matrix = Matrix4x4.TRS(new Vector3(36 * scale, (Screen.height - 432 * scale) / 2, 0),
                    Quaternion.identity, new Vector3(scale, scale, 1));
                Box(0, 0, 492, 432, new Color(.025f, .044f, .06f, .96f));
                Box(0, 0, 492, 3, accent);
                Text(24, 16, "亮度校准", 23, Color.white);
                bool live = correction && correction.lastFrame >= Time.frameCount - 1;
                Text(340, 16, !adjusting ? "SDR · 原画面" :
                    live ? "SDR · 实时预览" : "SDR · 等待画面", 15, accent);
                Text(24, 54, hints[selected], 16, muted);
                GUI.color = Color.white;
                GUI.DrawTexture(new Rect(24, 98, 444, 64), preview, ScaleMode.StretchToFill, false);
                Text(24, 165, "两排色块从左到右应逐渐变亮，尽量分清相邻色阶。", 15, muted);
                for (int i = 0; i < 3; i++)
                {
                    int y = 208 + 42 * i;
                    Color color = selected == i ? accent : muted;
                    if (selected == i) Box(8, y + 4, 3, 24, accent);
                    Text(24, y, labels[i], 17, color);
                    Box(127, y + 15, 264, 3, new Color(.29f, .34f, .38f));
                    Box(258, y + 10, 2, 13, muted);
                    Box(256 + 4.4f * values[i], y + 6, 6, 21, color);
                    Text(418, y, values[i].ToString("+0;-0;0"), 18, color);
                }
                Box(24, 342, 444, 1, new Color(.2f,.25f,.28f));
                Text(24, 354, "上下选择    左右调整    按住 F7 对照原画面", 16, muted);
                Text(24, 388, "F8 保存并关闭      F9 取消      F6 全部归零", 16, accent);
            }
            finally
            {
                RenderTexture.active = active;
                GUI.matrix = oldMatrix;
                GUI.color = oldColor;
                GUI.depth = oldDepth;
            }
        }

        void OnDisable()
        {
            if (current == this) current = null;
            if (open && material) Close(false);
            Detach();
        }

        void OnDestroy()
        {
            Detach();
            if (material) Destroy(material);
            if (ramp) Destroy(ramp);
            if (preview) Destroy(preview);
            if (font) Destroy(font);
        }
    }

    public sealed class Correction : MonoBehaviour
    {
        public Material effect;
        public int lastFrame = -2;
        void OnRenderImage(RenderTexture source, RenderTexture destination)
        {
            if (effect)
            {
                Graphics.Blit(source, destination, effect);
                if (lastFrame < 0) Debug.Log("[RepubliqueSDR] First scene blit " + source.width + "x" + source.height);
                lastFrame = Time.frameCount;
            }
            else Graphics.Blit(source, destination);
        }
    }
}
