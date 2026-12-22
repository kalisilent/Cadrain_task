
param([switch]$Worker)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
function Wait-WinRTResult($op,[type]$type) {
    $task=$asTask.MakeGenericMethod($type).Invoke($null,@($op))
    $task.GetAwaiter().GetResult()
}
$ocr=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]::TryCreateFromUserProfileLanguages()
if (!$ocr) {throw 'No Windows OCR language installed'}
function Read-FrameWords([IO.MemoryStream]$memory){
$bitmap=$null
$stream=[System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($memory)
try {
    $decoder=Wait-WinRTResult ([Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap=Wait-WinRTResult ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime])
    $result=Wait-WinRTResult ($ocr.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime])
    $lines=@(foreach($line in $result.Lines) {
        $words=@(foreach($word in $line.Words){
            $r=$word.BoundingRect
            @{text=$word.Text;box=@($r.X,$r.Y,($r.X+$r.Width),($r.Y+$r.Height))}
        })
        @{words=$words}
    })
    @{width=$bitmap.PixelWidth;height=$bitmap.PixelHeight;lines=$lines} | ConvertTo-Json -Depth 8 -Compress
} finally {
    if ($bitmap) {$bitmap.Dispose()}
    $stream.Dispose()
}
}
if ($Worker) {
    while ($null -ne ($line=[Console]::ReadLine())) {
        $memory=[IO.MemoryStream]::new([Convert]::FromBase64String($line))
        [Console]::WriteLine((Read-FrameWords $memory))
        $line=$null
    }
} else {
    $memory=[IO.MemoryStream]::new()
    [Console]::OpenStandardInput().CopyTo($memory)
    $memory.Position=0
    Read-FrameWords $memory
}
