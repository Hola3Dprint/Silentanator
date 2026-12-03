"""Theme-aware Windhawk presets for the shortcut's two shell surfaces."""

TASKBAR = 'windows-11-taskbar-styler'
QUICK_SETTINGS = 'windows-11-notification-center-styler'

NETWORK_ICON = ('SystemTray.OmniButton#ControlCenterButton > * > StackPanel > ContentPresenter[1] > '
                'SystemTray.IconView > * > SystemTray.TextIconContent > * > ')
WIFI_BUTTON = ('ControlCenter.PaginatedToggleButton#ToggleButton'
               '[AutomationProperties.AutomationId=Microsoft.QuickAction.WiFi]')
WIFI_POPUP = WIFI_BUTTON + ' > ContentPresenter#ContentPresenter'
FIRST_TILE = 'GridView#RootGridView > * > GridViewItem[1] > * > '
SPLIT_BUTTON = FIRST_TILE + 'ControlCenter.PaginatedToggleButton#SplitL2Button > ContentPresenter#ContentPresenter'


def themed_brush(resource):
    return f'<SolidColorBrush Color="{{ThemeResource {resource}}}" />'


def popup_colors():
    return [
        *(f'Background{state}:={themed_brush("ControlFillColor" + fill)}' for state, fill in (
            ('', 'Default'), ('@Normal', 'Default'), ('@PointerOver', 'Secondary'), ('@Pressed', 'Tertiary'),
            ('@Checked', 'Default'), ('@CheckedPointerOver', 'Secondary'), ('@CheckedPressed', 'Tertiary'))),
        *(f'Foreground{state}:={themed_brush("TextFillColorPrimary")}' for state in (
            '', '@Checked', '@CheckedPointerOver', '@CheckedPressed')),
    ]


SLASHED_WIFI = (
    '<Viewbox Width="18" Height="18" IsHitTestVisible="False"><Canvas Width="20" Height="20">'
    '<Path StrokeThickness="1.45" StrokeStartLineCap="Round" StrokeEndLineCap="Round" '
    'Data="M 2.3,7.4 Q 4,5.8 6,5.1 M 9.2,4.5 Q 14,4.2 17.7,7.4 M 4.7,10 Q 6.2,8.7 8.2,8.3 '
    'M 12.5,8.7 Q 14,9.2 15.3,10 M 7,12.5 Q 8.9,11 11.1,11.6 M 10,15.1 L 10.1,15.1 M 3.2,3.2 L 16.8,16.8">'
    f'<Path.Stroke>{themed_brush("TextFillColorPrimary")}</Path.Stroke></Path></Canvas></Viewbox>'
)

PRESETS = {
    TASKBAR: (
        (NETWORK_ICON + 'SystemTray.AdaptiveTextBlock#Base > TextBlock#InnerTextBlock',
         ['Text:=&#xF384;', 'Foreground:=' + themed_brush('TextFillColorSecondary')]),
        (NETWORK_ICON + 'SystemTray.AdaptiveTextBlock#Underlay, ' + NETWORK_ICON + 'SystemTray.AdaptiveTextBlock#AccentOverlay',
         ['Opacity=0']),
    ),
    QUICK_SETTINGS: (
        (WIFI_POPUP + '@CommonStates, ' + SPLIT_BUTTON + '@CommonStates', popup_colors()),
        (FIRST_TILE + 'ContentPresenter#Content > StackPanel > TextBlock', ['Text=Wi-Fi']),
        (WIFI_POPUP, ['Content:=' + SLASHED_WIFI]),
    ),
}


def is_wifi_preset(mod, settings):
    if mod == TASKBAR:
        return 'Text:=&#xF384;' in settings.values() and any(
            'ControlCenterButton' in value for key, value in settings.items() if key.endswith('.target') and isinstance(value, str))
    return any('Microsoft.QuickAction.WiFi' in value for key, value in settings.items()
               if key.endswith('.target') and isinstance(value, str)) and any(
        isinstance(value, str) and value.startswith('Content:=<Viewbox') for value in settings.values())


def with_preset(mod, settings):
    if is_wifi_preset(mod, settings):
        return settings
    if settings.get('theme') or any(value for key, value in settings.items()
                                    if key.startswith('controlStyles[') and key.endswith('.target')):
        raise RuntimeError(f'{mod} already has a different Windhawk theme. Back up those styles before using this shortcut.')
    configured = {key: value for key, value in settings.items() if not key.startswith('controlStyles[')}
    for index, (target, styles) in enumerate(PRESETS[mod]):
        configured[f'controlStyles[{index}].target'] = target
        for style_index, style in enumerate(styles):
            configured[f'controlStyles[{index}].styles[{style_index}]'] = style
    return configured
