#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Install','Standard','Restore','ImportVR','RestoreText')]
    [string]$Action,
    [Parameter(Mandatory)][string]$GamePath,
    [string]$VRPath,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$data = Join-Path (Resolve-Path -LiteralPath $GamePath).ProviderPath 'Republique_Data'
$managed = Join-Path $data 'Managed'
$backup = Join-Path $GamePath 'Republique-ZH-backup-20421263'
$work = Join-Path $backup ([guid]::NewGuid().ToString())
$src = Join-Path $PSScriptRoot 'source'
function Assert-Closed {
    if (Get-Process -Name Republique -ErrorAction SilentlyContinue) { throw 'Exit Republique first.' }
}
function Assert-Hash($Path, $Expected) {
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -notin $Expected) {
        throw "Unsupported build, modified file or invalid output: $Path"
    }
}
function Save-Original($Live, $Saved, $Hash) {
    if (!(Test-Path -LiteralPath $Saved)) {
        Assert-Hash $Live $Hash
        $copy = Join-Path $work 'backup.tmp'
        [IO.File]::Copy($Live, $copy)
        Assert-Hash $copy $Hash
        [IO.File]::Move($copy, $Saved)
    }
    Assert-Hash $Saved $Hash
}
Assert-Closed
$backup = [IO.Path]::GetFullPath($backup, $PWD.ProviderPath)
$work = Join-Path $backup (Split-Path $work -Leaf)
[void][IO.Directory]::CreateDirectory($work)
try {
    if ($Action -in 'ImportVR','RestoreText') {
        $original = 'D181780ABE80D05B24138634B66C7378DC2077B872193CCA6CC8A7FFF15860D8'
        $previousText = 'CF90619FB4E4152181B3860A157B20ED1471A3694FACCD3B0A62794A66A4F9D6'
        $firstReview = 'CFF3FA6039D2BC8EE0240A9EC7CAB5AEC4FABF0FD189A2CCB94973346B776D9C'
        $secondReview = '970AD045A7F239544EEC2B169F87C585447225FF32A695ECF44F007F8FE28796'
        $chapter1 = '344E18108E84012EBD7462714889880D97CE52D0818411A58E8CD7BA6CDF3E1C'
        $chapter2 = '9E5666ACF9B590582B2F423757BFA0B16F32580145C794FF9BF2B4125B3B5F2F'
        $chapter5 = 'C4AB8E2E4D2A5C03326E72B602B0C408A6ED9349092C96D7FC6943776A13184F'
        $cross = '60BECD5B4C633123DB9872701A31EE5BBCAF594FB75C885D1691690980703451'
        $context = '604F61999CCECEA01820D560A48B9CBA24B0C3EB7C86192F23EA373F3148611A'
        $register = '1696AD83DE085AD5191F5FBEA5D3DF7F9CEAA2B506475CBEDAD827AC670F75AA'
        $charges = '82CA44F9A56B1E3F85E0BB3BD674A57BC087B2384F81256B9AC1976BBC31F3CF'
        $passports = 'EF5A7352AB50C98696D645FCB9EA2E6E587B201F6BC7D3A9EAFE04B6B4E21686'
        $chapter1Scenes = 'C3453EAE9D4D09E51BF560949B37ED0FA193D5D5BFED43F6E276930EF0083A06'
        $chapter2Scenes = '61DDE56352C5EE5B311269C34F496CAD21A88D3D22DE85538B3D47C2A531C08B'
        $chapter3Scenes = '18861D9A2DE2CFC42EE803234D49987FED43B682EB0AA6F4DAB687BF9DD2920A'
        $chapter4Scenes = '8E492A23D4A0354F12855C3F7E2825A7CE2E0D01411B4330F6685A57A9984588'
        $chapter5Scenes = 'FC0886547A9982DE412D48D2B6991BAB77328A9223BCB749F7CF9254DB8C147F'
        $crossScenes = 'A8C97E4A58F8DF25F06C2A31E7F557C686A3BB3412C76A06008724213F5A5694'
        $sideStories = '4D4C0809DDA344C85177763A446E794BABD2177E429DE30A9A2725EB391C7887'
        $miscCommentary = '78AF6F54F70629225EC99CB87A687C8FD76DB1E93E7302EB54E8E1EE37D01200'
        $fullCommentary = '095C8D0A47F49EA82DC526DA6F87A231506D21A271D3B7F3513A76EEDBD0B9CE'
        $patched = '2729850D7887DD7235D14777245FC2A8A139AA85A6DF08919822BE22B006BB0C'
        $live = Join-Path $data 'data.unity3d'
        $saved = Join-Path $backup 'data.unity3d'
        $target = Join-Path $work 'output.unity3d'
        $current = (Get-FileHash -LiteralPath $live).Hash
        if ($current -notin $original,$previousText,$firstReview,$secondReview,$chapter1,$chapter2,$chapter5,$cross,$context,$register,$charges,$passports,$chapter1Scenes,$chapter2Scenes,$chapter3Scenes,$chapter4Scenes,$chapter5Scenes,$crossScenes,$sideStories,$miscCommentary,$fullCommentary,$patched) { throw "Unsupported PC archive: $live" }
        if ($Action -eq 'ImportVR') {
            if ($current -eq $patched) { Assert-Hash $saved $original; return }
            if (!$VRPath) { throw 'ImportVR requires -VRPath.' }
            $vr = Join-Path $VRPath 'RepubliqueVR_Data\data.unity3d'
            Assert-Hash $vr 'A1686A903176E0E493D43FFFCEB41AB561F8473D5BAB9A52D36A5CD4DAC6FD80'
            Save-Original $live $saved $original
            $port = Join-Path $work 'port.unity3d'
            & $Python "$src/transplant-vr-text.py" $saved $vr $port
            if ($LASTEXITCODE) { throw 'VR import failed.' }
            & $Python "$src/polish-pc-text.py" $port $vr $target
            if ($LASTEXITCODE) { throw 'Text review failed.' }
            Assert-Hash $target $patched
        } else {
            if ($current -eq $original) { return }
            Assert-Hash $saved $original
            [IO.File]::Copy($saved, $target)
            Assert-Hash $target $original
        }
        Assert-Hash $live $current
        Assert-Closed
        [IO.File]::Move($target, $live, $true)
    } else {
        $entries = Get-Content -LiteralPath "$PSScriptRoot/hashes.json" -Raw | ConvertFrom-Json
        $variant = @{Install='Adaptive'; Standard='Patched'; Restore='Original'}[$Action]
        $before = @{}
        foreach ($e in $entries) {
            $live = Join-Path $managed $e.Name
            Assert-Hash $live @($e.Original,$e.Adaptive,$e.Patched,$e.PreviousAdaptive,$e.PreviousStandard,$e.ControlsAdaptive)
            Save-Original $live (Join-Path $backup $e.Name) $e.Original
            $before[$e.Name] = (Get-FileHash -LiteralPath $live).Hash
        }
        if ($Action -eq 'Restore') {
            foreach ($e in $entries) { [IO.File]::Copy("$backup/$($e.Name)", "$work/$($e.Name)") }
        } else {
            $options = @($backup,$work,$managed)
            if ($Action -eq 'Standard') { $options += '--standard' }
            dotnet run --project "$src/Patch.csproj" -- @options
            if ($LASTEXITCODE) { throw 'DLL generation failed.' }
        }
        foreach ($e in $entries) {
            Assert-Hash "$work/$($e.Name)" $e.$variant
            Assert-Hash "$managed/$($e.Name)" $before[$e.Name]
        }
        Assert-Closed
        $done = @()
        try {
            foreach ($e in $entries) {
                $name = $e.Name
                [IO.File]::Replace("$work/$name", "$managed/$name", "$work/$name.old")
                $done += $name
            }
        } catch {
            foreach ($name in $done) { [IO.File]::Move("$work/$name.old", "$managed/$name", $true) }
            throw
        }
    }
    Write-Host "Completed: $Action"
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
