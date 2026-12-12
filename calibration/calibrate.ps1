#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Install','Restore','Check')][string]$Action,
    [Parameter(Mandatory)][string]$GamePath
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $GamePath).ProviderPath
$managed = Join-Path $root 'Republique_Data/Managed'
$main = Join-Path $managed 'Assembly-CSharp.dll'
$extra = Join-Path $managed 'RepubliqueCalibration.dll'
$backup = Join-Path $root 'Republique-ZH-backup-20421263/Calibration'
$state = Join-Path $backup 'installed.json'
$repo = Split-Path $PSScriptRoot -Parent
$known = (Get-Content "$repo/hashes.json" -Raw | ConvertFrom-Json | Where-Object Name -eq 'Assembly-CSharp.dll')
function Get-CalibrationHash($path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
function Assert-RepubliqueClosed {
    if (Get-Process -Name Republique -ErrorAction SilentlyContinue) { throw 'Exit Republique before changing files.' }
}
function Assert-InstalledCalibration($info) {
    if ((Get-CalibrationHash $main) -ne $info.main -or (Get-CalibrationHash $extra) -ne $info.extra) {
        throw 'Game or calibration DLL changed. No files replaced.'
    }
}
if ($Action -ne 'Check') { Assert-RepubliqueClosed }
$before = Get-CalibrationHash $main
if (Test-Path -LiteralPath $state) {
    $info = Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
    Assert-InstalledCalibration $info
    if ($Action -ne 'Restore') { Write-Output 'Calibration installed and verified.'; return }
} else {
    if ($Action -eq 'Restore') { throw 'No calibration backup found.' }
    if (Test-Path -LiteralPath $extra) { throw "Unexpected file: $extra" }
    if ($before -notin $known.Original,$known.Adaptive,$known.Patched) { throw 'Unsupported game build or DLL variant.' }
}
[void][IO.Directory]::CreateDirectory($backup)
$work = Join-Path $backup ([guid]::NewGuid().ToString())
[void][IO.Directory]::CreateDirectory($work)
$target = Join-Path $work 'Assembly-CSharp.dll'
$helper = Join-Path $work 'RepubliqueCalibration.dll'
try {
    if ($Action -eq 'Restore') {
        if ($info.before -notin $known.Original,$known.Adaptive,$known.Patched) { throw 'Unknown backup hash.' }
        $saved = Join-Path $backup "$($info.before).dll"
        [IO.File]::Copy($saved,$target)
        if ((Get-CalibrationHash $target) -ne $info.before) { throw 'Backup hash mismatch.' }
        Assert-RepubliqueClosed
        Assert-InstalledCalibration $info
        [IO.File]::Replace($target,$main,"$work/calibrated.dll")
        if ((Get-CalibrationHash $main) -ne $info.before) { throw 'Restore verification failed.' }
        Remove-Item -LiteralPath $extra
        Remove-Item -LiteralPath $state
        Write-Output "Restored $($info.before)"
        return
    }

    $sdk = dotnet --list-sdks | Where-Object { $_ -match '^\d+\.\d+\.\d+ \[' } | Select-Object -Last 1
    if ($sdk -notmatch '^(\S+) \[(.+)\]$') { throw 'Install a .NET SDK.' }
    $compiler = Join-Path $Matches[2] "$($Matches[1])/Roslyn/bincore/csc.dll"
    $packages = if ($env:NUGET_PACKAGES) { $env:NUGET_PACKAGES } else { "$HOME/.nuget/packages" }
    $cecil = Join-Path $packages 'mono.cecil/0.11.6/lib/netstandard2.0/Mono.Cecil.dll'
    if (!(Test-Path -LiteralPath $cecil)) {
        dotnet restore "$repo/source/Patch.csproj"
        if ($LASTEXITCODE -ne 0) { throw 'Mono.Cecil restore failed.' }
    }
    Add-Type -Path $cecil
    $refs = @('mscorlib','System','UnityEngine','UnityEngine.CoreModule','UnityEngine.IMGUIModule',
              'UnityEngine.TextRenderingModule','UnityEngine.InputModule','UnityEngine.SharedInternalsModule',
              'UnityEngine.VideoModule','UnityEngine.AudioModule','Assembly-CSharp-firstpass') |
        ForEach-Object { "/reference:$managed/$_.dll" }
    $sources = @('Calibration.cs','RenderProbe.cs','RenderInputCapture.cs','VideoPrototype.cs','VideoSubtitles.cs') |
        ForEach-Object { Join-Path $PSScriptRoot $_ }
    $tracks = Get-ChildItem -LiteralPath "$PSScriptRoot/subtitles" -File -Filter '*.srt' |
        Sort-Object Name | ForEach-Object { "/resource:$($_.FullName),$($_.Name)" }
    dotnet $compiler /nologo /nostdlib /noconfig /target:library /deterministic /optimize+ /langversion:7.3 "/out:$helper" @refs @sources @tracks
    if ($LASTEXITCODE -ne 0) { throw 'Calibration compilation failed.' }

    $resolver = [Mono.Cecil.DefaultAssemblyResolver]::new()
    $resolver.AddSearchDirectory($managed)
    $options = [Mono.Cecil.ReaderParameters]::new()
    $options.AssemblyResolver = $resolver
    $game = [Mono.Cecil.ModuleDefinition]::ReadModule($main,$options)
    $mod = [Mono.Cecil.ModuleDefinition]::ReadModule($helper,$options)
    try {
        $hook = $mod.GetType('RepubliqueSDR.Calibration').Methods | Where-Object Name -eq Attach
        $start = $game.GetType('ImageCorrectorController').Methods | Where-Object Name -eq Start
        if (!$hook -or !$start -or $start.Body.Instructions[0].OpCode.Name -ne 'ldarg.0') { throw 'Unexpected calibration hook.' }
        $il = $start.Body.GetILProcessor()
        $first = $start.Body.Instructions[0]
        $il.InsertBefore($first,$il.Create([Mono.Cecil.Cil.OpCodes]::Ldarg_0))
        $il.InsertBefore($first,$il.Create([Mono.Cecil.Cil.OpCodes]::Call,$game.ImportReference($hook)))
        $subtitleHook = $mod.GetType('RepubliqueSDR.VideoSubtitles').Methods | Where-Object Name -eq Select
        $subtitleRef = $game.ImportReference($subtitleHook)
        foreach ($entry in @(
            @{ Type = 'GuppySpace.FmvMenu'; Field = 'm_VideoPlayer'; Parameters = 3 }
            @{ Type = 'UINetworkBar'; Field = '_criPlayer'; Parameters = 2 }
        )) {
            $type = $game.GetType($entry.Type)
            $movie = $type.Methods | Where-Object { $_.Name -eq 'PlayFmv' -and $_.Parameters.Count -eq $entry.Parameters }
            $field = $type.Fields | Where-Object Name -eq $entry.Field
            if (!$movie -or !$field -or $movie.Parameters[0].ParameterType.FullName -ne 'System.String') {
                throw "Unexpected FMV entry point: $($entry.Type)"
            }
            $il = $movie.Body.GetILProcessor()
            $first = $movie.Body.Instructions[0]
            $il.InsertBefore($first,$il.Create([Mono.Cecil.Cil.OpCodes]::Ldarg_0))
            $il.InsertBefore($first,$il.Create([Mono.Cecil.Cil.OpCodes]::Ldarg_0))
            $il.InsertBefore($first,$il.Create([Mono.Cecil.Cil.OpCodes]::Ldfld,$field))
            $il.InsertBefore($first,$il.Create([Mono.Cecil.Cil.OpCodes]::Ldarg_1))
            $il.InsertBefore($first,$il.Create([Mono.Cecil.Cil.OpCodes]::Call,$subtitleRef))
        }
        $game.Write($target)
    } finally {
        $mod.Dispose()
        $game.Dispose()
        $resolver.Dispose()
    }
    $verify = [Mono.Cecil.ModuleDefinition]::ReadModule($target)
    try {
        $start = $verify.GetType('ImageCorrectorController').Methods | Where-Object Name -eq Start
        $call = $start.Body.Instructions[1]
        if ($call.OpCode.Name -ne 'call' -or $call.Operand.FullName -ne 'System.Void RepubliqueSDR.Calibration::Attach(UnityEngine.Component)' -or
            $call.Operand.DeclaringType.Scope.Name -ne 'RepubliqueCalibration') { throw 'Hook verification failed.' }
        foreach ($type in @('GuppySpace.FmvMenu','UINetworkBar')) {
            $movie = $verify.GetType($type).Methods | Where-Object Name -eq PlayFmv | Select-Object -First 1
            if ($movie.Body.Instructions[4].Operand.FullName -ne
                'System.Void RepubliqueSDR.VideoSubtitles::Select(UnityEngine.Component,UnityEngine.Component,System.String)') {
                throw "Subtitle hook verification failed: $type"
            }
        }
    } finally { $verify.Dispose() }
    if ($Action -eq 'Check') { Write-Output 'Compilation and hook verified.'; return }

    $saved = Join-Path $backup "$before.dll"
    if (!(Test-Path -LiteralPath $saved)) { [IO.File]::Copy($main,$saved) }
    $info = @{before=$before;main=(Get-CalibrationHash $target);extra=(Get-CalibrationHash $helper)}
    $info | ConvertTo-Json | Set-Content -LiteralPath "$work/installed.json"
    Assert-RepubliqueClosed
    if ((Get-CalibrationHash $saved) -ne $before -or (Get-CalibrationHash $main) -ne $before) { throw 'Base DLL changed.' }
    [IO.File]::Move($helper,$extra)
    $replaced = $false
    try {
        [IO.File]::Replace($target,$main,"$work/previous.dll")
        $replaced = $true
        Assert-InstalledCalibration $info
        [IO.File]::Move("$work/installed.json",$state)
    } catch {
        if ($replaced) { [IO.File]::Move("$work/previous.dll",$main,$true) }
        Remove-Item -LiteralPath $extra
        throw
    }
    Write-Output "Installed $($info.main)"
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
