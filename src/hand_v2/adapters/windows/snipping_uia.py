"""Invoke only the Snipping Tool's full-screen mode, without mouse or key input."""
import time


def capture_fullscreen(command, allowed):
    import comtypes
    from comtypes.client import CreateObject
    from comtypes.gen import UIAutomationClient as U

    comtypes.CoInitializeEx(0)
    try:
        uia=CreateObject(U.CUIAutomation8,interface=U.IUIAutomation2)
        uia.ConnectionTimeout=400;uia.TransactionTimeout=400
        root=uia.ElementFromHandle(command.target_snapshot.hwnd)
        pid=command.target_snapshot.pid

        def guard():
            if not allowed():raise OSError('snipping operation cancelled or target changed')

        def unique(parent,property_id,value):
            values=parent.FindAll(U.TreeScope_Descendants,uia.CreatePropertyCondition(property_id,value))
            if values.Length!=1:raise OSError('snipping control missing or ambiguous')
            return values.GetElement(0)

        guard()
        # The main editor requires New after mode selection. An overlay captures
        # immediately on selection; never issue New there (would duplicate it).
        new=root.FindAll(U.TreeScope_Descendants,uia.CreatePropertyCondition(U.UIA_AutomationIdPropertyId,'NewCaptureButton'))
        if new.Length>1:raise OSError('ambiguous new capture control')
        button=new.GetElement(0) if new.Length==1 else None
        if button is not None:
            # Windows remembers video mode between sessions. Never let New
            # start a recording when the user requested a still screenshot.
            switch=unique(root,U.UIA_AutomationIdPropertyId,'CaptureModeToggleSwitch')
            toggle=switch.GetCurrentPattern(U.UIA_TogglePatternId).QueryInterface(U.IUIAutomationTogglePattern)
            mode=toggle.CurrentToggleState
            if mode==U.ToggleState_On:
                guard();toggle.Toggle()
            elif mode!=U.ToggleState_Off:
                raise OSError('capture mode is indeterminate')
            deadline=time.monotonic()+.8
            while toggle.CurrentToggleState!=U.ToggleState_Off and time.monotonic()<deadline:
                guard();time.sleep(.02)
            if toggle.CurrentToggleState!=U.ToggleState_Off:
                raise OSError('photo mode not confirmed')
            guard()
            button=unique(root,U.UIA_AutomationIdPropertyId,'NewCaptureButton')
        combo=unique(root,U.UIA_AutomationIdPropertyId,'SnippingModeComboBox')
        guard()
        combo.GetCurrentPattern(U.UIA_ExpandCollapsePatternId).QueryInterface(U.IUIAutomationExpandCollapsePattern).Expand()
        deadline=time.monotonic()+.8
        matches={}
        while time.monotonic()<deadline:
            guard()
            windows=uia.GetRootElement().FindAll(U.TreeScope_Children,uia.CreatePropertyCondition(U.UIA_ProcessIdPropertyId,pid))
            matches={}
            for index in range(windows.Length):
                combos=windows.GetElement(index).FindAll(U.TreeScope_Descendants,
                    uia.CreatePropertyCondition(U.UIA_AutomationIdPropertyId,'SnippingModeComboBox'))
                for j in range(combos.Length):
                    active=combos.GetElement(j)
                    pattern=active.GetCurrentPattern(U.UIA_ExpandCollapsePatternId).QueryInterface(U.IUIAutomationExpandCollapsePattern)
                    if pattern.CurrentExpandCollapseState!=U.ExpandCollapseState_Expanded:continue
                    lists=active.FindAll(U.TreeScope_Descendants,
                        uia.CreatePropertyCondition(U.UIA_ControlTypePropertyId,U.UIA_ListItemControlTypeId))
                    for k in range(lists.Length):
                        item=lists.GetElement(k)
                        if not item.CurrentIsOffscreen and item.CurrentName.casefold() in ('전체 화면','full screen','fullscreen'):
                            matches[tuple(item.GetRuntimeId())]=item
            if matches:break
            time.sleep(.02)
        if len(matches)!=1:raise OSError('full-screen capture mode missing or ambiguous')
        guard()
        item=next(iter(matches.values()))
        item.GetCurrentPattern(U.UIA_SelectionItemPatternId).QueryInterface(U.IUIAutomationSelectionItemPattern).Select()
        if button is not None:
            guard()
            button.GetCurrentPattern(U.UIA_InvokePatternId).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
    except Exception as exc:
        raise OSError('Windows full-screen control unavailable') from exc
    finally:comtypes.CoUninitialize()
