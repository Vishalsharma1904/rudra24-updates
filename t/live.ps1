$o="$PWD\out\live"; mkdir $o -Force | Out-Null; $log="$o\log.txt"; $pr="$env:LOCALAPPDATA\Programs\Rudra24 Boost\Rudra24Boost.exe"; mkdir (Split-Path $pr),"$env:LOCALAPPDATA\Rudra24Boost" -Force | Out-Null; cp t\from-live.exe $pr
"before "+(gi $pr).VersionInfo.FileVersion | Tee-Object -Append $log; Start-Process $pr; $t=Get-Date; while(((Get-Date)-$t).TotalSeconds -lt 120 -and (gi $pr).VersionInfo.FileVersion -ne '2.5.1'){Start-Sleep 1}
"after $([int]((Get-Date)-$t).TotalSeconds) s: "+(gi $pr).VersionInfo.FileVersion+" "+(Get-FileHash $pr).Hash | Tee-Object -Append $log
iwr https://rudra24-boost.vercel.app/Rudra24Boost.exe -OutFile C:\dl.exe; "download from the site: "+(gi C:\dl.exe).VersionInfo.FileVersion+" "+(Get-FileHash C:\dl.exe).Hash | Tee-Object -Append $log
