<#
.SYNOPSIS
Write a UTF-8 transcript to WAV using an installed Windows System.Speech voice.
.EXAMPLE
.\synthesize_windows.ps1 -InputPath .\script.txt -OutputPath .\script.wav -Language en-US
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$InputPath,
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [Parameter(Mandatory = $true)][string]$Language,
    [string]$VoiceName,
    [ValidateRange(-10, 10)][int]$Rate = 0
)
$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'This helper requires Windows and System.Speech.' }
if ($Language -notmatch '^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$') { throw 'Use a BCP-47 language tag, e.g. en-US, ja-JP or es-ES.' }
$xmatrixInput = (Resolve-Path -LiteralPath $InputPath).ProviderPath
$xmatrixOutput = [IO.Path]::GetFullPath($OutputPath)
if ([IO.Path]::GetExtension($xmatrixOutput) -ine '.wav') { throw 'OutputPath must use the .wav extension; this helper writes WAV audio.' }
if ([string]::Equals($xmatrixInput, $xmatrixOutput, [StringComparison]::OrdinalIgnoreCase)) { throw 'Input and output must be different files.' }
if (Test-Path -LiteralPath $xmatrixOutput) { throw 'Output already exists; choose a new output path.' }
$xmatrixText = [IO.File]::ReadAllText($xmatrixInput, [Text.Encoding]::UTF8)
if ([string]::IsNullOrWhiteSpace($xmatrixText)) { throw 'Transcript is empty.' }
Add-Type -AssemblyName System.Speech
$xmatrixSpeaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
$xmatrixOutputStarted = $false
try {
    $xmatrixBase = $Language.Split('-')[0].ToLowerInvariant()
    $xmatrixVoices = @($xmatrixSpeaker.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName.ToLowerInvariant() -eq $xmatrixBase
    } | Sort-Object @{ Expression = { $_.VoiceInfo.Culture.Name -eq $Language }; Descending = $true })
    if ($VoiceName) { $xmatrixVoices = @($xmatrixVoices | Where-Object { $_.VoiceInfo.Name -eq $VoiceName }) }
    if ($xmatrixVoices.Count -eq 0) { throw "No enabled System.Speech voice matches '$Language' (and requested VoiceName, if supplied). No audio was generated." }
    $xmatrixChosen = $null
    # Windows can enumerate stale/unusable registrations: try only matching-language voices.
    foreach ($xmatrixCandidate in $xmatrixVoices) {
        try {
            $xmatrixSpeaker.SelectVoice($xmatrixCandidate.VoiceInfo.Name)
            $xmatrixChosen = $xmatrixCandidate.VoiceInfo
            break
        } catch { }
    }
    if ($null -eq $xmatrixChosen) { throw "Installed voices for '$Language' could not be selected. No audio was generated." }
    $xmatrixSpeaker.Rate = $Rate
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($xmatrixOutput)) | Out-Null
    $xmatrixSpeaker.SetOutputToWaveFile($xmatrixOutput)
    $xmatrixOutputStarted = $true
    $xmatrixSpeaker.Speak($xmatrixText)
    $xmatrixSpeaker.SetOutputToNull()
    [PSCustomObject]@{ Output = $xmatrixOutput; Voice = $xmatrixChosen.Name; Culture = $xmatrixChosen.Culture.Name; Rate = $Rate }
} catch {
    $xmatrixSpeaker.Dispose()
    if ($xmatrixOutputStarted -and (Test-Path -LiteralPath $xmatrixOutput)) { Remove-Item -LiteralPath $xmatrixOutput }
    throw
} finally {
    $xmatrixSpeaker.Dispose()
}
