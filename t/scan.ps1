$ErrorActionPreference='Continue'; $o="$PWD\out"; mkdir $o -Force|Out-Null; $log="$o\scan.txt"; function L($s){ $s|Out-String -Width 300|Tee-Object -Append $log }
# turn cloud protection on, exactly what makes an !ml / cloud detection fire
Set-MpPreference -MAPSReporting Advanced -SubmitSamplesConsent SendAllSamples -DisableRemovableDriveScanning $true -EA 0
& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -SignatureUpdate 2>&1 | Out-Null
$s=Get-MpComputerStatus; L ("Defender engine "+$s.AMEngineVersion+"  AV signatures "+$s.AntivirusSignatureVersion+"  updated "+$s.AntivirusSignatureLastUpdated+"  cloud "+$s.AMRunningMode)
foreach($f in 'boost-2.4.exe','boost-2.5.1.exe'){ $p="$PWD\t\$f"; L ("`n==== "+$f+"  sha256="+((Get-FileHash $p).Hash.ToLower())+"  bytes="+(gi $p).Length)
  $r=& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File $p -DisableRemediation 2>&1; L ("MpCmdRun exit "+$LASTEXITCODE); L ($r -join "`n") }
L "`n==== threats recorded"; L (Get-MpThreatDetection -EA 0 | sort InitialDetectionTime -desc | select -First 6 InitialDetectionTime,@{n='threat';e={($_.ThreatID)}},@{n='file';e={$_.Resources -join ';'}} | Format-List | Out-String -Width 300)
L (Get-MpThreat -EA 0 | select -First 6 ThreatName,SeverityID | Format-Table -A | Out-String -Width 200)
