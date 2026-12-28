$ErrorActionPreference='Continue'; $o="$PWD\out\win"; ni -Force -ItemType Directory $o | Out-Null; $log="$o\log.txt"; function L($s){ $s | Out-String -Width 300 | Tee-Object -Append $log }
Set-DisplayResolution -Width 1440 -Height 900 -Force 2>$null; Start-Sleep 2
$d="$PWD\t\drive.exe"; L (& $d size); L (Get-CimInstance Win32_OperatingSystem).Caption
ni -Force -ItemType Directory C:\Apps | Out-Null; foreach($n in 'MockChat','MockMusic','MockNotes','MockOther','MockOwn'){cp t\Mock.exe C:\Apps\$n.exe}
mkdir C:\B -Force | Out-Null; cp t\Rudra24Boost.exe C:\B\; cp t\old.exe C:\B\old24.exe
foreach($e in 'old24','Rudra24Boost'){ $p=Start-Process C:\B\$e.exe '--selftest' -WorkingDirectory C:\B -PassThru; $p | Wait-Process -Timeout 120 -ErrorAction SilentlyContinue; L "== selftest $e exit $($p.ExitCode)"; L (gc C:\B\rudra24-boost-test\report.txt); if($e -eq 'Rudra24Boost'){cp C:\B\rudra24-boost-test\shots\notch-open.png $o\self-notch.png -ErrorAction SilentlyContinue}; ri -Recurse -Force C:\B\rudra24-boost-test -ErrorAction SilentlyContinue }
$data="$env:LOCALAPPDATA\Rudra24Boost"; mkdir $data -Force | Out-Null
"1|C:\Apps\MockChat.exe`r`n1|C:\Apps\MockNotes.exe`r`n1|C:\Apps\MockOwn.exe`r`n0|C:\Apps\MockMusic.exe`r`n1|C:\Windows\System32\notepad.exe" | Set-Content -NoNewline -Encoding ascii $data\apps.txt
Start-Process C:\Apps\MockChat.exe '"Mock Chat" 300 0'; Start-Process C:\Apps\MockNotes.exe '"Mock Notes" 120 3'; Start-Process C:\Apps\MockOther.exe '"Mock Other" 90 0'; Start-Process C:\Apps\MockOwn.exe '"Mock Own" 60 1'; Start-Process C:\Apps\MockMusic.exe '"Mock Music" 200 0 hid'; Start-Sleep 3
$b=Start-Process C:\B\Rudra24Boost.exe -PassThru; Start-Sleep 12; L '== windows'; L (& $d wins); & $d shot $o\a0.bmp
$c0=(Get-Process -Id $b.Id).TotalProcessorTime.TotalMilliseconds; Start-Sleep 20; $q=Get-Process -Id $b.Id; L ("== at rest 20 s: cpu {0:n0} ms, private {1:n1} MB" -f ($q.TotalProcessorTime.TotalMilliseconds-$c0),($q.PrivateMemorySize64/1MB))
& $d move 720 12; Start-Sleep 1; & $d click 720 12; Start-Sleep 4; & $d shot $o\a1.bmp
L '== Close pressed for Mock Music (hidden)'; & $d click 870 551; Start-Sleep 5; & $d shot $o\a2.bmp; L (& $d alive MockMusic.exe MockChat.exe MockNotes.exe MockOther.exe MockOwn.exe)
& $d move 300 860; Start-Sleep 2
L '== minimise Mock Chat: must stay'; L (& $d min 'Mock Chat'); Start-Sleep 7; L (& $d alive MockChat.exe)
L '== X on Mock Chat (chosen, hides itself): must go'; L (& $d x 'Mock Chat'); L (& $d wins); Start-Sleep 8; L (& $d alive MockChat.exe)
L '== X on Mock Other (not chosen, hides itself): must stay'; L (& $d x 'Mock Other'); Start-Sleep 8; L (& $d alive MockOther.exe)
L '== X on Mock Notes (chosen, says no): must stay'; L (& $d x 'Mock Notes'); Start-Sleep 9; L (& $d alive MockNotes.exe)
L '== X on Mock Own (quits by itself)'; L (& $d x 'Mock Own'); Start-Sleep 5; L (& $d alive MockOwn.exe)
& $d move 720 12; Start-Sleep 1; & $d click 720 12; Start-Sleep 3; & $d shot $o\a3.bmp; & $d click 864 492; Start-Sleep 3; & $d shot $o\a4.bmp
L '== list on disk'; L (gc $data\apps.txt); L '== reopen Mock Chat'; Start-Process C:\Apps\MockChat.exe '"Mock Chat" 50 0'; Start-Sleep 3; L (& $d alive MockChat.exe Rudra24Boost.exe explorer.exe)
L '== Quit switch: Mock Music on'; & $d click 720 12; Start-Sleep 1; L (gc $data\apps.txt)
L '== crash file'; L (gc $data\crash.txt -ErrorAction SilentlyContinue)
Get-MpThreat -ErrorAction SilentlyContinue | L
Add-Type -AssemblyName System.Drawing; gci $o\*.bmp | %{ $i=[Drawing.Image]::FromFile($_.FullName); $i.Save($_.FullName.Replace('.bmp','.png')); $i.Dispose(); ri $_.FullName }
