$base = "C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\scripts\run_slot.bat"

$slots = @(
    @{name="morning";   time="08:00"}
    @{name="afternoon"; time="12:00"}
    @{name="evening";   time="17:00"}
    @{name="late";      time="21:00"}
)

foreach ($s in $slots) {
    $tn = "InstagramBot-$($s.name)"
    schtasks /create /tn $tn /tr "cmd.exe /c `"$base`" $($s.name)" /sc daily /st $s.time /f
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[v] $tn daily at $($s.time)"
    } else {
        Write-Host "[x] $tn FAILED"
    }
}

Write-Host "`nTasks created. Verify with: schtasks /query /tn `"InstagramBot-*`""
