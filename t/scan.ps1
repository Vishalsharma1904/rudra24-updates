$ErrorActionPreference='Continue'; $o="$PWD\out"; mkdir $o -Force|Out-Null; $log="$o\trials.txt"; if(Test-Path $log){ri $log}
function L($s){ $s|Out-String -Width 300|Tee-Object -Append $log }
Set-MpPreference -MAPSReporting Advanced -SubmitSamplesConsent SendAllSamples -EA 0
& "$env:ProgramFiles\Windows Defender\MpCmdRun.exe" -SignatureUpdate 2>&1 | Out-Null
$s=Get-MpComputerStatus; L ("Defender signatures "+$s.AntivirusSignatureVersion+"  engine "+$s.AMEngineVersion+"  time "+(Get-Date -Format o))
$mp="$env:ProgramFiles\Windows Defender\MpCmdRun.exe"
$files='a_base24.exe','b_mergedempty.exe','c_notch_noupdate.exe','d_full251.exe'
$res=@{}; foreach($f in $files){$res[$f]=@{clean=0;flag=0;names=@{}}}
foreach($round in 1..5){ foreach($f in $files){ $p="$PWD\t\$f"
  $r=& $mp -Scan -ScanType 3 -File $p -DisableRemediation 2>&1; $code=$LASTEXITCODE
  if($code -eq 0){ $res[$f].clean++ } else { $res[$f].flag++; $n=(($r|Select-String 'Threat\s+:').Line -replace '.*:\s*','').Trim(); if($n){$res[$f].names[$n]=1} }
  Start-Sleep -Milliseconds 400 } }
L "`n==== 5 trials each ===="
foreach($f in $files){ $x=$res[$f]; L ("{0,-24} CLEAN {1}/5   FLAGGED {2}/5   {3}" -f $f,$x.clean,$x.flag,(($x.names.Keys) -join ', ')) }
exit 0
