$ErrorActionPreference='Continue'; $o="$PWD\out\win"; mkdir $o -Force | Out-Null; $log="$o\log.txt"; function L($s){ $s | Out-String -Width 300 | Tee-Object -Append $log }; $d="$PWD\t\drive.exe"
Set-DisplayResolution -Width 1440 -Height 900 -Force 2>$null; Start-Sleep 2; mkdir C:\Apps,C:\B,"$env:LOCALAPPDATA\Rudra24Boost" -Force | Out-Null
foreach($n in 'Chat app','Music app','Notes app','Photo editor','Game launcher'){cp t\Mock.exe "C:\Apps\$n.exe"}; cp t\Rudra24Boost.exe C:\B\
"1|C:\Apps\Chat app.exe`r`n1|C:\Apps\Music app.exe`r`n0|C:\Apps\Game launcher.exe" | Set-Content -NoNewline -Encoding ascii "$env:LOCALAPPDATA\Rudra24Boost\apps.txt"
Start-Process 'C:\Apps\Chat app.exe' '"C" 512 0 hid'; Start-Process 'C:\Apps\Music app.exe' '"Mock Music" 286 0'; Start-Process 'C:\Apps\Game launcher.exe' '"G" 341 0 hid'; Start-Process 'C:\Apps\Photo editor.exe' '"P" 604 0'; Start-Process 'C:\Apps\Notes app.exe' '"N" 118 0'; Start-Sleep 3
Start-Process C:\B\Rudra24Boost.exe; Start-Sleep 9
L '== minimise Mock Music (chosen): must stay'; L (& $d min 'Mock Music'); Start-Sleep 7; L (& $d wins); L (Get-Process 'Music app' | select Name,Id)
& $d move 720 12; Start-Sleep 1; & $d click 720 12; Start-Sleep 5; & $d move 720 420; Start-Sleep 1; & $d shot $o\p1.bmp; & $d click 834 492; Start-Sleep 5; & $d move 720 420; Start-Sleep 2; & $d shot $o\p2.bmp; L (Get-Process 'Chat app','Game launcher','Music app','Notes app','Photo editor' -ErrorAction SilentlyContinue | select Name)
Add-Type -AssemblyName System.Drawing; gci $o\*.bmp | %{ $i=[Drawing.Image]::FromFile($_.FullName); $i.Save($_.FullName.Replace('.bmp','.png'),[Drawing.Imaging.ImageFormat]::Png); $i.Dispose(); ri $_.FullName }
