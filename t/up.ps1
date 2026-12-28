# an installed, running 2.4 and then the downloaded 2.5
$ErrorActionPreference='Continue'; $o="$PWD\out\win"; $log="$o\log.txt"; function L($s){ $s | Out-String -Width 300 | Tee-Object -Append $log }; $d="$PWD\t\drive.exe"; $pr="$env:LOCALAPPDATA\Programs\Rudra24 Boost\Rudra24Boost.exe"
Get-Process Rudra24Boost,old24 -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 2; mkdir (Split-Path $pr) -Force | Out-Null; cp t\old.exe $pr -Force
L '== update: installed 2.4 is running'; $a=Start-Process $pr -PassThru; Start-Sleep 6; mkdir C:\Dl -Force | Out-Null; cp t\Rudra24Boost.exe C:\Dl\Rudra24Boost.exe; $b=Start-Process C:\Dl\Rudra24Boost.exe -PassThru; Start-Sleep 9; & $d shot $o\u1.bmp
L (Get-Process Rudra24Boost -ErrorAction SilentlyContinue | select Id,Path,@{n='Ver';e={$_.MainModule.FileVersionInfo.FileVersion}} | ft -a); L ("on disk: "+(gi $pr).VersionInfo.FileVersion); L (& $d wins)
Add-Type -AssemblyName System.Drawing; gci $o\u*.bmp | %{ $i=[Drawing.Image]::FromFile($_.FullName); $i.Save($_.FullName.Replace('.bmp','.png'),[Drawing.Imaging.ImageFormat]::Png); $i.Dispose(); ri $_.FullName }
