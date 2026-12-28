$ErrorActionPreference='Continue'; $o="$PWD\out"; mkdir $o -Force|Out-Null; $log="$o\live.txt"; function L($s){ $s|Out-String -Width 300|Tee-Object -Append $log }
Set-MpPreference -MAPSReporting Advanced -SubmitSamplesConsent SendAllSamples -EA 0
& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -SignatureUpdate 2>&1 | Out-Null
$s=Get-MpComputerStatus; L ("Defender signatures "+$s.AntivirusSignatureVersion+"  updated "+$s.AntivirusSignatureLastUpdated)
$f="D:\Rudra24Boost.exe"; try{ Invoke-WebRequest "https://rudra24-boost.vercel.app/Rudra24Boost.exe" -OutFile $f -UseBasicParsing; L ("downloaded from live site: ver "+(gi $f).VersionInfo.FileVersion+"  sha256 "+((Get-FileHash $f).Hash.ToLower())+"  bytes "+(gi $f).Length) }catch{ L ("download error: "+$_.Exception.Message) }
$r=& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File $f -DisableRemediation 2>&1; L ("`nMpCmdRun exit "+$LASTEXITCODE); L ($r -join "`n")
L ("quarantined now: "+((Get-MpThreat -EA 0 | measure).Count))
