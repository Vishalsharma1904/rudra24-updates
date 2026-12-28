# does the installed app update itself, and does it refuse a changed file or a changed line?
$ErrorActionPreference='Continue'; $o="$PWD\out\win"; mkdir $o -Force | Out-Null; $log="$o\log.txt"; function L($s){ $s | Out-String -Width 300 | Tee-Object -Append $log }; $d="$PWD\t\drive.exe"
$pr="$env:LOCALAPPDATA\Programs\Rudra24 Boost\Rudra24Boost.exe"; $up="$env:LOCALAPPDATA\Rudra24Boost\update"; mkdir (Split-Path $pr),"$env:LOCALAPPDATA\Rudra24Boost" -Force | Out-Null
function Now(){ $p=Get-Process Rudra24Boost -ErrorAction SilentlyContinue; "running: "+(($p|%{$_.Path+' '+$_.MainModule.FileVersionInfo.FileVersion}) -join ' | ')+"   on disk: "+(gi $pr).VersionInfo.FileVersion+"   tried: "+(gc "$up\tried.txt" -ErrorAction SilentlyContinue) }
foreach($c in @('bad1',''),@('bad2',''),@('good','--tray'),@('good','')){ Get-Process Rudra24Boost -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 2; ri "$up\*" -Force -ErrorAction SilentlyContinue; cp "t\from-$($c[0]).exe" $pr -Force
 L "== $($c[0]) $($c[1])"; if($c[1]){Start-Process $pr $c[1]}else{Start-Process $pr}; Start-Sleep 5; L (Now); for($i=0;$i -lt 12;$i++){Start-Sleep 5; if((Now) -match 'on disk: 2\.5\.1'){break}}; Start-Sleep 14; L "after $(($i+1)*5+14) s"; L (Now); L (& $d wins) }
Start-Sleep 25; L "== still one copy, no loop"; L (Now); & $d shot $o\v.bmp
$q="$env:ProgramFiles\Windows Defender\MpCmdRun.exe"; if(Test-Path $q){ L "== Defender"; L (& $q -Scan -ScanType 3 -File "$PWD\t\good-b\Rudra24Boost.exe" -DisableRemediation 2>&1) }
& $d move 512 12; Start-Sleep 1; & $d click 512 12; Start-Sleep 4; & $d shot $o\w.bmp
Get-Process Rudra24Boost -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 1; ri -Recurse -Force "$env:LOCALAPPDATA\Programs\Rudra24 Boost","$env:LOCALAPPDATA\Rudra24Boost"
Add-Type -AssemblyName System.Drawing; gci $o\*.bmp | %{ $i=[Drawing.Image]::FromFile($_.FullName); $i.Save($_.FullName.Replace('.bmp','.png'),[Drawing.Imaging.ImageFormat]::Png); $i.Dispose(); ri $_.FullName }
