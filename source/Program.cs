using Mono.Cecil;
using Mono.Cecil.Cil;
using System.Security.Cryptography;

if (args.Length is not (3 or 4))
    throw new ArgumentException("Pass the original DLL directory, an output directory, the live Managed directory and optionally --standard.");

const int Mandarin = 10;
const string firstpass = "Assembly-CSharp-firstpass.dll";
const string main = "Assembly-CSharp.dll";

using var resolver = new DefaultAssemblyResolver();
resolver.AddSearchDirectory(args[0]);
resolver.AddSearchDirectory(args[2]);
using var shared = OpenOriginal(firstpass, "FECDD1EA3692D855A8A1EC96E31D0CFFC386E74C44F86ACE34F99F27F5DD6E1F");
using var game = OpenOriginal(main, "1886A1D264CED33B6647AA2359CBF233486C39740961411348F4C6EEC6E4B08B");

var localization = shared.GetType("LocalizationManager");
var languages = localization.NestedTypes.Single(type => type.Name == "Languages");
var chinese = languages.Fields.Single(field => field.Name == "Simplified_Mandarin");
if (!Equals(chinese.Constant, Mandarin))
    throw new InvalidDataException("Unexpected Simplified_Mandarin enum value.");

// Use Chinese for the fallback Steam language, including English and Simplified Chinese,
// which are both handled by the original fallback branch.
var steamLanguage = FindMethod(localization, "GetLanguageFromSteamString");
var fallback = steamLanguage.Body.Instructions[^2];
if (fallback.OpCode != OpCodes.Ldc_I4_0 || fallback.Next.OpCode != OpCodes.Ret)
    throw new InvalidDataException("Unexpected Steam language fallback.");
fallback.OpCode = OpCodes.Ldc_I4_S;
fallback.Operand = (sbyte)Mandarin;
var fonts = game.GetType("LocalizedFontManager");
var font = FindMethod(fonts, "GetDefaultFont");
var getFont = FindMethod(fonts, "GetFont");
var start = font.Body.Instructions[0];
InsertBefore(font, start,
    Instruction.Create(OpCodes.Ldarg_1),
    Instruction.Create(OpCodes.Ldc_I4_S, (sbyte)Mandarin),
    Instruction.Create(OpCodes.Bne_Un, start),
    Instruction.Create(OpCodes.Ldarg_0),
    Instruction.Create(OpCodes.Ldstr, "NotoSansCJKsc-Regular"),
    Instruction.Create(OpCodes.Call, getFont),
    Instruction.Create(OpCodes.Ret));

var scale = FindMethod(fonts, "GetDefaultScale");
start = scale.Body.Instructions[0];
InsertBefore(scale, start,
    Instruction.Create(OpCodes.Ldarg_1),
    Instruction.Create(OpCodes.Ldc_I4_S, (sbyte)Mandarin),
    Instruction.Create(OpCodes.Bne_Un, start),
    Instruction.Create(OpCodes.Ldc_R4, 0.7f),
    Instruction.Create(OpCodes.Ret));

// The keyboard diagram uses negative leading tuned for its original bitmap font.
// At 13 px, -13 and -30 leave no positive line advance for dynamic CJK glyphs.
{
    var controls = game.GetType("UIMainMenuPCControlsLocalization");
    var startControls = FindMethod(controls, "Start");
    var first = startControls.Body.Instructions[0];
    var language = game.ImportReference(FindMethod(localization, "GetCurrentLanguage"));
    var setSpacing = FindMethod(game.GetType("UILabel"), "set_spacingY");
    var setup = new List<Instruction>
    {
        Instruction.Create(OpCodes.Call, language),
        Instruction.Create(OpCodes.Ldc_I4_S, (sbyte)Mandarin),
        Instruction.Create(OpCodes.Bne_Un, first)
    };
    foreach (var key in new[] { "1", "2", "3", "4", "Q", "Shift", "WASD", "F" })
    {
        var field = controls.Fields.Single(f => f.Name == "_labelButton" + key);
        setup.Add(Instruction.Create(OpCodes.Ldarg_0));
        setup.Add(Instruction.Create(OpCodes.Ldfld, field));
        setup.Add(Instruction.Create(OpCodes.Ldc_I4_2));
        setup.Add(Instruction.Create(OpCodes.Callvirt, setSpacing));
    }
    InsertBefore(startControls, first, setup.ToArray());
}

if (args.Length == 3)
{
    // Give the CJK label enough logical height before requesting larger glyphs
    // from NGUI's existing dynamic TrueType font.
    var subtitles = game.GetType("UISubtitles");
    var initialize = FindMethod(subtitles, "Start");
    var height = FindMethod(subtitles, "AdjustHeight");
    var label = subtitles.Fields.Single(f => f.Name == "dialogLabel");
    var labelType = game.GetType("UILabel");
    var widget = game.GetType("UIWidget");
    var rect = game.GetType("UIRect");
    var top = rect.Fields.Single(f => f.Name == "topAnchor");
    var bottom = rect.Fields.Single(f => f.Name == "bottomAnchor");
    var anchorTarget = top.FieldType.Resolve().Fields.Single(f => f.Name == "target");
    var refs = height.Body.Instructions.Select(i => i.Operand).OfType<MethodReference>().ToArray();
    var componentTransform = refs.First(m => m.Name == "get_transform");
    var vector = refs.First(m => m.Name == "get_localPosition").ReturnType.Resolve();
    var add = game.ImportReference(FindMethod(vector, "op_Addition"));
    var getLanguage = game.ImportReference(FindMethod(localization, "GetCurrentLanguage"));
    var finish = initialize.Body.Instructions.Single(i => i.OpCode == OpCodes.Ret);
    var crisp = labelType.Fields.Single(f => f.Name == "keepCrispWhenShrunk");

    InsertBefore(initialize, finish,
        Instruction.Create(OpCodes.Call, getLanguage),
        Instruction.Create(OpCodes.Ldc_I4_S, (sbyte)Mandarin),
        Instruction.Create(OpCodes.Bne_Un, finish),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Ldfld, top),
        Instruction.Create(OpCodes.Ldnull),
        Instruction.Create(OpCodes.Stfld, anchorTarget),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Ldfld, bottom),
        Instruction.Create(OpCodes.Ldnull),
        Instruction.Create(OpCodes.Stfld, anchorTarget),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Callvirt, FindMethod(rect, "ResetAnchors")),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Ldc_I4_1),
        Instruction.Create(OpCodes.Callvirt, FindMethod(widget, "set_rawPivot")),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Ldc_I4_1),
        Instruction.Create(OpCodes.Callvirt, FindMethod(labelType, "set_overflowMethod")),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Ldc_I4_2),
        Instruction.Create(OpCodes.Stfld, crisp));

    var root = game.GetType("UIRoot");
    var adjustment = root.Methods.Single(m => m.Name == "GetPixelSizeAdjustment" &&
        !m.IsStatic && m.Parameters.Count == 1 && m.Parameters[0].ParameterType.Name == "Int32");
    var engineMethods = game.GetMemberReferences().OfType<MethodReference>().ToArray();
    MethodReference EngineMethod(string owner, string name) =>
        engineMethods.First(m => m.DeclaringType.FullName == owner && m.Name == name);
    var screenHeight = EngineMethod("UnityEngine.Screen", "get_height");
    var screenWidth = EngineMethod("UnityEngine.Screen", "get_width");
    var round = EngineMethod("UnityEngine.Mathf", "RoundToInt");

    // Keep the actual 1440p spacing (including the original label's spacing)
    // once. Subsequent resizes always start from that baseline.
    FieldDefinition AddField(string name, TypeReference type)
    {
        var field = new FieldDefinition(name, FieldAttributes.Private, type);
        subtitles.Fields.Add(field);
        return field;
    }
    var lineSpacing = AddField("zhBaseLineSpacing", game.TypeSystem.Single);
    var lastHeight = AddField("zhScreenHeight", game.TypeSystem.Int32);
    var lastWidth = AddField("zhScreenWidth", game.TypeSystem.Int32);
    var metrics = new MethodDefinition("ApplyChineseSubtitleMetrics",
        MethodAttributes.Private | MethodAttributes.HideBySig, game.TypeSystem.Void);
    subtitles.Methods.Add(metrics);
    var il = metrics.Body.GetILProcessor();
    var densityRoot = new VariableDefinition(root);
    var ratio = new VariableDefinition(game.TypeSystem.Single);
    metrics.Body.Variables.Add(densityRoot);
    metrics.Body.Variables.Add(ratio);
    metrics.Body.InitLocals = true;
    var done = Instruction.Create(OpCodes.Ret);
    var applySize = Instruction.Create(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Call, screenHeight);
    il.Emit(OpCodes.Ldc_I4_0);
    il.Emit(OpCodes.Ble, done);
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Call, screenHeight);
    il.Emit(OpCodes.Stfld, lastHeight);
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Call, screenWidth);
    il.Emit(OpCodes.Stfld, lastWidth);
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Ldfld, label);
    il.Emit(OpCodes.Callvirt, FindMethod(rect, "get_root"));
    il.Emit(OpCodes.Stloc, densityRoot);

    // NGUI requests glyphs at logicalSize / pixelDensity. Apply the ratio
    // of *logical* heights to avoid counting the root's own scaling twice.
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Ldfld, lastHeight);
    il.Emit(OpCodes.Conv_R4);
    il.Emit(OpCodes.Ldc_R4, 1440f);
    il.Emit(OpCodes.Div);
    il.Emit(OpCodes.Stloc, ratio);
    il.Emit(OpCodes.Ldloc, densityRoot);
    il.Emit(OpCodes.Brfalse, applySize);
    il.Emit(OpCodes.Ldloc, ratio);
    il.Emit(OpCodes.Ldloc, densityRoot);
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Ldfld, lastHeight);
    il.Emit(OpCodes.Callvirt, adjustment);
    il.Emit(OpCodes.Mul);
    il.Emit(OpCodes.Ldloc, densityRoot);
    il.Emit(OpCodes.Ldc_I4, 1440);
    il.Emit(OpCodes.Callvirt, adjustment);
    il.Emit(OpCodes.Div);
    il.Emit(OpCodes.Stloc, ratio);

    void ScaledInt(float reference)
    {
        il.Emit(OpCodes.Ldc_R4, reference);
        il.Emit(OpCodes.Ldloc, ratio);
        il.Emit(OpCodes.Mul);
        il.Emit(OpCodes.Call, round);
    }

    il.Append(applySize);
    il.Emit(OpCodes.Ldfld, label);
    ScaledInt(780f);
    ScaledInt(136f);
    il.Emit(OpCodes.Callvirt, FindMethod(widget, "SetDimensions"));
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Ldfld, label);
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Ldfld, lineSpacing);
    il.Emit(OpCodes.Ldloc, ratio);
    il.Emit(OpCodes.Mul);
    il.Emit(OpCodes.Callvirt, FindMethod(labelType, "set_floatSpacingY"));
    il.Emit(OpCodes.Ldarg_0);
    il.Emit(OpCodes.Ldfld, label);
    ScaledInt(32f);
    il.Emit(OpCodes.Callvirt, FindMethod(labelType, "set_fontSize"));
    il.Append(done);

    InsertBefore(initialize, finish,
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Callvirt, FindMethod(labelType, "get_effectiveSpacingY")),
        Instruction.Create(OpCodes.Ldc_R4, 5f),
        Instruction.Create(OpCodes.Add),
        Instruction.Create(OpCodes.Stfld, lineSpacing),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Dup),
        Instruction.Create(OpCodes.Callvirt, FindMethod(labelType, "get_effectiveSpacingX")),
        Instruction.Create(OpCodes.Callvirt, FindMethod(labelType, "set_floatSpacingX")),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Ldc_I4_1),
        Instruction.Create(OpCodes.Callvirt, FindMethod(labelType, "set_useFloatSpacing")),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Call, metrics));
    // Position by the actual viewport corners on each cue, including after
    // the game's safe area changes. Keep the label's existing depth.
    var setText = FindMethod(subtitles, "SetText");
    // Reposition an already-visible cue when a window is resized. The
    // zero-height cache also marks instances using the other languages.
    var refresh = new MethodDefinition("LateUpdate",
        MethodAttributes.Private | MethodAttributes.HideBySig, game.TypeSystem.Void);
    subtitles.Methods.Add(refresh);
    var update = refresh.Body.GetILProcessor();
    var resized = Instruction.Create(OpCodes.Ldarg_0);
    var skip = Instruction.Create(OpCodes.Ret);
    update.Emit(OpCodes.Ldarg_0);
    update.Emit(OpCodes.Ldfld, lastHeight);
    update.Emit(OpCodes.Brfalse, skip);
    update.Emit(OpCodes.Call, screenHeight);
    update.Emit(OpCodes.Ldarg_0);
    update.Emit(OpCodes.Ldfld, lastHeight);
    update.Emit(OpCodes.Bne_Un, resized);
    update.Emit(OpCodes.Call, screenWidth);
    update.Emit(OpCodes.Ldarg_0);
    update.Emit(OpCodes.Ldfld, lastWidth);
    update.Emit(OpCodes.Beq, skip);
    update.Append(resized);
    update.Emit(OpCodes.Call, metrics);
    update.Emit(OpCodes.Ldarg_0);
    update.Emit(OpCodes.Ldarg_0);
    update.Emit(OpCodes.Call, FindMethod(subtitles, "GetText"));
    update.Emit(OpCodes.Call, setText);
    update.Append(skip);
    var safeArea = subtitles.Fields.Single(f => f.Name == "safeArea");
    var transform = componentTransform.ReturnType.Resolve();
    var getWorldPosition = game.ImportReference(FindMethod(transform, "get_position"));
    var setWorldPosition = game.ImportReference(FindMethod(transform, "set_position"));
    var lerp = game.ImportReference(FindMethod(vector, "Lerp"));
    var subtract = game.ImportReference(FindMethod(vector, "op_Subtraction"));
    var multiply = game.ImportReference(vector.Methods.Single(m => m.Name == "op_Multiply" &&
        m.Parameters[0].ParameterType.Name == "Vector3" && m.Parameters[1].ParameterType.Name == "Single"));
    var z = game.ImportReference(vector.Fields.Single(f => f.Name == "z"));
    var vectorRef = game.ImportReference(vector);
    var corners = new VariableDefinition(new ArrayType(vectorRef));
    var target = new VariableDefinition(vectorRef);
    setText.Body.Variables.Add(corners);
    setText.Body.Variables.Add(target);
    start = setText.Body.Instructions[0];

    InsertBefore(setText, start,
        Instruction.Create(OpCodes.Call, getLanguage),
        Instruction.Create(OpCodes.Ldc_I4_S, (sbyte)Mandarin),
        Instruction.Create(OpCodes.Bne_Un, start),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, safeArea),
        Instruction.Create(OpCodes.Brfalse, start),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, safeArea),
        Instruction.Create(OpCodes.Callvirt, FindMethod(widget, "get_worldCorners")),
        Instruction.Create(OpCodes.Stloc, corners),
        Instruction.Create(OpCodes.Ldloc, corners),
        Instruction.Create(OpCodes.Ldc_I4_1),
        Instruction.Create(OpCodes.Ldelem_Any, vectorRef),
        Instruction.Create(OpCodes.Ldloc, corners),
        Instruction.Create(OpCodes.Ldc_I4_2),
        Instruction.Create(OpCodes.Ldelem_Any, vectorRef),
        Instruction.Create(OpCodes.Ldc_R4, 0.5f),
        Instruction.Create(OpCodes.Call, lerp),
        Instruction.Create(OpCodes.Ldloc, corners),
        Instruction.Create(OpCodes.Ldc_I4_0),
        Instruction.Create(OpCodes.Ldelem_Any, vectorRef),
        Instruction.Create(OpCodes.Ldloc, corners),
        Instruction.Create(OpCodes.Ldc_I4_1),
        Instruction.Create(OpCodes.Ldelem_Any, vectorRef),
        Instruction.Create(OpCodes.Call, subtract),
        Instruction.Create(OpCodes.Ldc_R4, 0.015f),
        Instruction.Create(OpCodes.Call, multiply),
        Instruction.Create(OpCodes.Call, add),
        Instruction.Create(OpCodes.Stloc, target),
        Instruction.Create(OpCodes.Ldloca, target),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Callvirt, componentTransform),
        Instruction.Create(OpCodes.Callvirt, getWorldPosition),
        Instruction.Create(OpCodes.Ldfld, z),
        Instruction.Create(OpCodes.Stfld, z),
        Instruction.Create(OpCodes.Ldarg_0),
        Instruction.Create(OpCodes.Ldfld, label),
        Instruction.Create(OpCodes.Callvirt, componentTransform),
        Instruction.Create(OpCodes.Ldloc, target),
        Instruction.Create(OpCodes.Callvirt, setWorldPosition));
}
Directory.CreateDirectory(args[1]);
shared.Write(Path.Combine(args[1], firstpass));
game.Write(Path.Combine(args[1], main));

ModuleDefinition OpenOriginal(string name, string expected)
{
    var path = Path.Combine(args[0], name);
    using var stream = File.OpenRead(path);
    if (!Convert.ToHexString(SHA256.HashData(stream)).Equals(expected, StringComparison.Ordinal))
        throw new InvalidDataException($"Unsupported or already modified game file: {path}");
    return ModuleDefinition.ReadModule(path, new ReaderParameters { InMemory = true, AssemblyResolver = resolver });
}

static MethodDefinition FindMethod(TypeDefinition type, string name) =>
    type.Methods.Single(method => method.Name == name);

static void InsertBefore(MethodDefinition method, Instruction start, params Instruction[] instructions)
{
    var il = method.Body.GetILProcessor();
    foreach (var instruction in instructions)
        il.InsertBefore(start, instruction);
}
