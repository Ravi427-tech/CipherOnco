import os
import sys

def create_shortcut():
    desktop = os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
    if not os.path.exists(desktop):
        print("Desktop path not found:", desktop)
        return

    shortcut_path = os.path.join(desktop, "CareAI Oncology Workstation.lnk")
    target = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Launch_CareAI_App.bat"))
    working_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    
    # Use PowerShell to create Windows shortcut via WScript.Shell
    ps_cmd = f'''
    $WshShell = New-Object -comObject WScript.Shell
    $Shortcut = $WshShell.CreateShortcut("{shortcut_path}")
    $Shortcut.TargetPath = "{target}"
    $Shortcut.WorkingDirectory = "{working_dir}"
    $Shortcut.Description = "CareAI Oncology Platform - Hospital Clinical Workstation"
    $Shortcut.Save()
    '''
    
    import subprocess
    result = subprocess.run(["powershell", "-Command", ps_cmd], capture_output=True, text=True)
    if result.returncode == 0:
        print(f"SUCCESS: Desktop shortcut created at {shortcut_path}")
    else:
        print("Error creating shortcut:", result.stderr)

if __name__ == "__main__":
    create_shortcut()
