Add-Type -AssemblyName System.Windows.Forms
$form=New-Object System.Windows.Forms.Form
$form.Text='Offline Voice Test'
$form.Width=450
$form.Height=270
$button=New-Object System.Windows.Forms.Button
$button.Text='Preferences'
$button.Width=160
$form.Controls.Add($button)
$check=New-Object System.Windows.Forms.CheckBox
$check.Text='Notifications'
$check.Width=220
$check.Top=50
$check.Visible=$false
$form.Controls.Add($check)
$edit=New-Object System.Windows.Forms.TextBox
$edit.AccessibleName='Search'
$edit.Top=100
$edit.Visible=$false
$form.Controls.Add($edit)
$button.Add_Click({$check.Visible=$true;$edit.Visible=$true})
$form.Add_Shown({[Console]::WriteLine($form.Handle.ToInt64());[Console]::Out.Flush()})
$timer=New-Object System.Windows.Forms.Timer
$timer.Interval=30000
$timer.Add_Tick({$form.Close()})
$timer.Start()
[System.Windows.Forms.Application]::Run($form)
