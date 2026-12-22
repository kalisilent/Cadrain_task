# Offline WinForms example. Read only the controls created here, never the desktop.
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,UIAutomationClient,UIAutomationTypes,WindowsBase
$window=[Windows.Forms.Panel]::new()
$window.Location=[Drawing.Point]::new(50,90)
$window.ClientSize=[Drawing.Size]::new(820,350)
$window.BackColor=[Drawing.Color]::White
$font=[Drawing.Font]::new('Segoe UI',14)
$window.Font=$font
$bitmap=[Drawing.Bitmap]::new(820,350)
$buffer=[IO.MemoryStream]::new()
try {
    $title=[Windows.Forms.Label]::new()
    $title.SetBounds(0,0,820,62)
    $title.BackColor=[Drawing.Color]::FromArgb(21,53,76)
    $title.ForeColor=[Drawing.Color]::White
    $title.Text='    Workspace    /    Account settings'
    $title.TextAlign='MiddleLeft'
    $window.Controls.Add($title)
    $fields=@()
    $top=90
    foreach ($entry in @(
        @{key='Work email';value='sam@example.org'},
        @{key='Customer reference';value='mulberry'},
        @{key='Password';value='fictional-only'},
        @{key='Display mode';value='Compact'}
    )) {
        $label=[Windows.Forms.Label]::new()
        $label.SetBounds(32,$top,233,35)
        $label.Text=$entry.key
        $label.TextAlign='MiddleLeft'
        $box=[Windows.Forms.TextBox]::new()
        $box.SetBounds(280,$top,490,35)
        $box.AccessibleName=$entry.key
        $box.UseSystemPasswordChar=($entry.key -eq 'Password')
        $box.Text=$entry.value
        $window.Controls.Add($label)
        $window.Controls.Add($box)
        $fields+=$box
        $top+=62
    }
    $window.CreateControl()
    $origin=$window.PointToScreen([Drawing.Point]::Empty)
    $lines=@(foreach($control in $fields) {
        $element=[Windows.Automation.AutomationElement]::FromHandle($control.Handle)
        $bounds=$element.Current.BoundingRectangle
        if ($element.Current.ProcessId -ne $PID -or $bounds.IsEmpty) {throw 'Invalid control'}
        $accessible=$control.AccessibilityObject
        $secure=$element.Current.IsPassword -or (($accessible.State -band [Windows.Forms.AccessibleStates]::Protected) -ne 0)
        if ($control.UseSystemPasswordChar -and !$secure) {throw 'Expected a protected field'}
        # A local product rule treats customer references as private, even ordinary words.
        $private=$secure -or ($accessible.Name -eq 'Customer reference')
        $role=if ($secure) {'password'} else {'edit'}
        $text=if ($secure) {''} else {$accessible.Value}
        $word=@{text=$text;role=$role;sensitive=$private;box=@($bounds.Left,$bounds.Top,$bounds.Right,$bounds.Bottom)}
        @{words=@($word)}
    })
    $window.DrawToBitmap($bitmap,$window.ClientRectangle)
    # Hidden edit controls do not paint their contents in DrawToBitmap.
    # Render this fictional fixture separately from the UI Automation results.
    $graphics=[Drawing.Graphics]::FromImage($bitmap)
    try {
        foreach ($control in $fields) {
            $display=if ($control.UseSystemPasswordChar) {'●●●●●●●●'} else {$control.Text}
            $graphics.DrawRectangle([Drawing.Pens]::LightSlateGray,$control.Bounds)
            $graphics.DrawString($display,$font,[Drawing.Brushes]::MidnightBlue,($control.Left+6),($control.Top+3))
        }
    } finally { $graphics.Dispose() }
    $bitmap.Save($buffer,[Drawing.Imaging.ImageFormat]::Png)
    $trace=@{origin=@($origin.X,$origin.Y);width=820;height=350;lines=$lines;frame_id=[Guid]::NewGuid().ToString('N')}
    @{png=[Convert]::ToBase64String($buffer.ToArray());ax=$trace} | ConvertTo-Json -Compress -Depth 9
} finally {
    $buffer.Dispose()
    $bitmap.Dispose()
    $window.Dispose()
    $font.Dispose()
}
