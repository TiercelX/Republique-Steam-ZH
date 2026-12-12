#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $GamePath,
    [string] $FFmpeg = 'ffmpeg',
    [string] $FFprobe = 'ffprobe'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $GamePath).ProviderPath
$assets = Join-Path $root 'Republique_Data/StreamingAssets'
$cache = Join-Path $root 'Republique-ZH-backup-20421263/VideoPrototype'
$samples = @(
    @{ Name = 'AbilitySmall_Wiretap'; Frames = 11; Width = 160; Height = 96; Audio = $false }
    @{ Name = 'Event_TV02'; Frames = 466; Width = 1280; Height = 720; Audio = $true }
)
foreach ($sample in $samples) {
    if (!(Test-Path -LiteralPath (Join-Path $assets "$($sample.Name).usm") -PathType Leaf)) {
        throw "Missing original clip: $($sample.Name).usm"
    }
}

[void][IO.Directory]::CreateDirectory($cache)
foreach ($sample in $samples) {
    $source = Join-Path $assets "$($sample.Name).usm"
    $target = Join-Path $cache "$($sample.Name).mp4"
    $staged = Join-Path $cache "$([guid]::NewGuid()).mp4"
    try {
        $argsForConversion = @(
            '-nostdin','-v','error','-xerror','-i',$source,'-map','0:v:0','-map','0:a:0?',
            '-c:v','libx264','-preset','fast','-crf','17','-pix_fmt','yuv420p','-fps_mode','passthrough',
            '-c:a','aac','-b:a','192k','-movflags','+faststart',$staged
        )
        & $FFmpeg @argsForConversion
        if ($LASTEXITCODE) { throw "Video conversion failed: $source" }

        $entries = 'stream=codec_type,codec_name,width,height,nb_read_frames,duration'
        $metadata = & $FFprobe -v error -count_frames -show_entries $entries -of json $staged
        if ($LASTEXITCODE) { throw "Video validation failed: $staged" }
        $streams = ($metadata -join [Environment]::NewLine | ConvertFrom-Json).streams
        $video = @($streams | Where-Object codec_type -eq 'video')
        $audio = @($streams | Where-Object codec_type -eq 'audio')
        if ($video.Count -ne 1 -or $video[0].codec_name -ne 'h264' -or
            [int]$video[0].nb_read_frames -ne $sample.Frames -or
            $video[0].width -ne $sample.Width -or $video[0].height -ne $sample.Height) {
            throw "Unexpected video metadata: $($sample.Name)"
        }
        if ($sample.Audio) {
            if ($audio.Count -ne 1 -or $audio[0].codec_name -ne 'aac' -or [int]$audio[0].nb_read_frames -le 0 -or
                [Math]::Abs([double]$video[0].duration - [double]$audio[0].duration) -gt .1) {
                throw "Missing or misaligned story audio: $($sample.Name)"
            }
        } elseif ($audio.Count) {
            throw "Unexpected terminal preview audio: $($sample.Name)"
        }
        [IO.File]::Move($staged, $target, $true)
        Write-Output "$($sample.Name): $($sample.Frames) frames, audio=$($sample.Audio) -> $target"
    } finally {
        [IO.File]::Delete($staged)
    }
}
