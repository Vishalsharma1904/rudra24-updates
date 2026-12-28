$ErrorActionPreference='Continue'; $o="$PWD\out"; mkdir $o -Force|Out-Null; $log="$o\iso.txt"; function L($s){ $s|Out-String -Width 300|Tee-Object -Append $log }
Set-MpPreference -MAPSReporting Advanced -SubmitSamplesConsent SendAllSamples -EA 0
& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -SignatureUpdate 2>&1 | Out-Null
$s=Get-MpComputerStatus; L ("Defender signatures "+$s.AntivirusSignatureVersion+"  updated "+$s.AntivirusSignatureLastUpdated+"  engine "+$s.AMEngineVersion)
foreach($f in 'boost-2.4.exe','boost-2.5.1.exe'){ $p="$PWD\t\$f"; if(!(Test-Path $p)){L ($f+": missing");continue}
  L ("`n==== "+$f+"  sha256="+((Get-FileHash $p).Hash.ToLower()))
  foreach($n in 1,2){ $r=& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File $p -DisableRemediation 2>&1
    $hit=($r | Select-String 'Threat\s+:' ) -join '; '; L ("  try $n exit "+$LASTEXITCODE+"  "+(if($LASTEXITCODE -eq 0){'CLEAN'}else{'FLAGGED '+$hit})) } }
