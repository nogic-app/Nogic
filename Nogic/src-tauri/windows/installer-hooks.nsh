; Guarantee both shortcuts for every install, including silent and passive
; runs where the NSIS finish page (and its shortcut checkbox) never appears.
; Tauri 2's NSIS config has no createDesktopShortcut/createStartMenuShortcut
; keys (unknown fields fail config parsing), so the hooks own the behaviour.
; Pin the installer title instead of relying on the default language string.
Caption "Nogic Setup - Version 1.3.0"

!macro NSIS_HOOK_POSTINSTALL
  StrCpy $0 "en"
  IntCmp $LANGUAGE 1036 NogicLanguageFrench 0 0
  IntCmp $LANGUAGE 1025 NogicLanguageArabic 0 0
  IntCmp $LANGUAGE 1034 NogicLanguageSpanish 0 0
  IntCmp $LANGUAGE 2070 NogicLanguagePortuguese 0 0
  Goto NogicLanguageMapped

  NogicLanguageFrench:
    StrCpy $0 "fr"
    Goto NogicLanguageMapped
  NogicLanguageArabic:
    StrCpy $0 "ar"
    Goto NogicLanguageMapped
  NogicLanguageSpanish:
    StrCpy $0 "es"
    Goto NogicLanguageMapped
  NogicLanguagePortuguese:
    StrCpy $0 "pt"

  NogicLanguageMapped:
  CreateDirectory "$APPDATA\com.nogic.app"
  FileOpen $1 "$APPDATA\com.nogic.app\installer_language.txt" w
  FileWrite $1 "$0"
  FileClose $1

  WriteRegStr SHCTX "Software\Microsoft\Windows\CurrentVersion\Uninstall\Nogic" "DisplayIcon" "$INSTDIR\nogic.exe"

  CreateShortCut "$DESKTOP\${PRODUCTNAME}.lnk" "$INSTDIR\${MAINBINARYNAME}.exe"
  CreateDirectory "$SMPROGRAMS"
  CreateShortCut "$SMPROGRAMS\${PRODUCTNAME}.lnk" "$INSTDIR\${MAINBINARYNAME}.exe"
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  Delete "$DESKTOP\${PRODUCTNAME}.lnk"
  Delete "$SMPROGRAMS\${PRODUCTNAME}.lnk"
  RMDir "$SMPROGRAMS"
!macroend
