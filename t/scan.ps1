$ErrorActionPreference='Continue'; $o="$PWD\out"; mkdir $o -Force|Out-Null; $log="$o\iso.txt"; if(Test-Path $log){ri $log}
function L($s){ $s|Out-String -Width 300|Tee-Object -Append $log }
Set-MpPreference -MAPSReporting Advanced -SubmitSamplesConsent SendAllSamples -EA 0
& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -SignatureUpdate 2>&1 | Out-Null
$s=Get-MpComputerStatus; L ("Defender signatures "+$s.AntivirusSignatureVersion)
foreach($f in 'boost-2.5.1.exe','boost-2.5.1-noupdate.exe'){ $p="$PWD\t\$f"; if(!(Test-Path $p)){L ($f+": MISSING");continue}
  L ("`n==== "+$f)
  foreach($n in 1,2){ $r=& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File $p -DisableRemediation 2>&1; $code=$LASTEXITCODE
    $hit=($r | Select-String 'Threat\s+:').Line -join '; '
    if($code -eq 0){ L ("  try $n : CLEAN") } else { L ("  try $n : FLAGGED ("+$hit.Trim()+")") } } }
exit 0
