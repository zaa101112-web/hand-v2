"""Contract tests for the native boundary; do not access the desktop."""
import sys
from types import SimpleNamespace as NS

import pytest

from hand_v2.adapters.windows.snipping_uia import capture_fullscreen


class Collection(list):
    @property
    def Length(self):return len(self)
    def GetElement(self,index):return self[index]


class Element:
    def __init__(self,events,*,pid=42,automation_id='',kind='',name='',children=(),expanded=False,offscreen=False):
        self.events=events;self.pid=pid;self.automation_id=automation_id;self.kind=kind
        self.CurrentName=name;self.children=list(children);self.CurrentIsOffscreen=offscreen
        self.CurrentExpandCollapseState=int(expanded);self.on_select=lambda:None
        self.CurrentToggleState=0;self.toggle_changes=True
    def FindAll(self,scope,condition):
        key,value=condition
        items=list(self.children)
        if scope=='descendants':
            for item in items:items.extend(item.children)
        return Collection(item for item in items if getattr(item,key)==value)
    def GetCurrentPattern(self,_):return self
    def QueryInterface(self,_):return self
    def GetRuntimeId(self):return (id(self),)
    def Expand(self):self.CurrentExpandCollapseState=1;self.events.append('expand')
    def Select(self):self.events.append('select');self.on_select()
    def Invoke(self):self.events.append('new')
    def Toggle(self):
        self.events.append('photo')
        if self.toggle_changes:self.CurrentToggleState=0


def environment(monkeypatch,*,editor=True):
    events=[]
    full=Element(events,kind='list',name='전체 화면')
    combo=Element(events,automation_id='SnippingModeComboBox',children=[full])
    button=Element(events,automation_id='NewCaptureButton')
    toggle=Element(events,automation_id='CaptureModeToggleSwitch')
    root=Element(events,children=[combo]+([button,toggle] if editor else []))
    desktop=Element(events,children=[root])
    uia=NS(ElementFromHandle=lambda hwnd:root,GetRootElement=lambda:desktop,
           CreatePropertyCondition=lambda key,value:(key,value))
    interface=NS(CUIAutomation8=object(),IUIAutomation2=object(),
        TreeScope_Descendants='descendants',TreeScope_Children='children',
        UIA_AutomationIdPropertyId='automation_id',UIA_ProcessIdPropertyId='pid',
        UIA_ControlTypePropertyId='kind',UIA_ListItemControlTypeId='list',
        UIA_ExpandCollapsePatternId='expand',IUIAutomationExpandCollapsePattern=object(),
        UIA_SelectionItemPatternId='select',IUIAutomationSelectionItemPattern=object(),
        UIA_InvokePatternId='invoke',IUIAutomationInvokePattern=object(),ExpandCollapseState_Expanded=1)
    interface.UIA_TogglePatternId='toggle';interface.IUIAutomationTogglePattern=object()
    interface.ToggleState_Off=0;interface.ToggleState_On=1
    monkeypatch.setitem(sys.modules,'comtypes',NS(CoInitializeEx=lambda mode:events.append('init'),
                                               CoUninitialize=lambda:events.append('uninit')))
    monkeypatch.setitem(sys.modules,'comtypes.client',NS(CreateObject=lambda *args,**kwargs:uia))
    monkeypatch.setitem(sys.modules,'comtypes.gen',NS(UIAutomationClient=interface))
    command=NS(target_snapshot=NS(hwnd=123,pid=42))
    return NS(events=events,full=full,combo=combo,root=root,desktop=desktop,command=command,uia=uia,toggle=toggle)


@pytest.mark.parametrize('editor,expected',[(True,['init','expand','select','new','uninit']),
                                          (False,['init','expand','select','uninit'])])
def test_editor_invokes_new_once_but_overlay_only_selects_fullscreen(monkeypatch,editor,expected):
    e=environment(monkeypatch,editor=editor)
    capture_fullscreen(e.command,lambda:True)
    assert e.events==expected
    assert e.uia.ConnectionTimeout==e.uia.TransactionTimeout==400


def test_ignores_other_process_and_collapsed_or_hidden_controls(monkeypatch):
    e=environment(monkeypatch)
    for pid,expanded in [(999,True),(42,False)]:
        item=Element(e.events,kind='list',name='Full screen')
        combo=Element(e.events,automation_id='SnippingModeComboBox',expanded=expanded,children=[item])
        e.desktop.children.append(Element(e.events,pid=pid,children=[combo]))
    e.combo.children.append(Element(e.events,kind='list',name='Full screen',offscreen=True))
    capture_fullscreen(e.command,lambda:True)
    assert e.events==['init','expand','select','new','uninit']


def test_ambiguous_fullscreen_items_abort_without_capture(monkeypatch):
    e=environment(monkeypatch)
    e.combo.children.append(Element(e.events,kind='list',name='Full screen'))
    with pytest.raises(OSError):capture_fullscreen(e.command,lambda:True)
    assert e.events==['init','expand','uninit']


def test_cancel_between_mode_selection_and_new_prevents_capture(monkeypatch):
    e=environment(monkeypatch);cancelled=[]
    e.full.on_select=lambda:cancelled.append(True)
    with pytest.raises(OSError):capture_fullscreen(e.command,lambda:not cancelled)
    assert e.events==['init','expand','select','uninit']


def test_remembered_video_mode_is_changed_to_photo_before_selecting_fullscreen(monkeypatch):
    e=environment(monkeypatch);e.toggle.CurrentToggleState=1
    capture_fullscreen(e.command,lambda:True)
    assert e.events==['init','photo','expand','select','new','uninit']


@pytest.mark.parametrize('state',[1,2])
def test_failed_or_indeterminate_mode_switch_never_starts_recording(monkeypatch,state):
    e=environment(monkeypatch);e.toggle.CurrentToggleState=state;e.toggle.toggle_changes=False
    with pytest.raises(OSError):capture_fullscreen(e.command,lambda:True)
    assert 'new' not in e.events and 'select' not in e.events


def test_missing_mode_control_in_editor_fails_without_capture(monkeypatch):
    e=environment(monkeypatch);e.root.children.remove(e.toggle)
    with pytest.raises(OSError):capture_fullscreen(e.command,lambda:True)
    assert e.events==['init','uninit']
