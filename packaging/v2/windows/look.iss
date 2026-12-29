[Code]
// How the windows of the installer and of the uninstaller are drawn. What each one says is in screens.iss.
//
// Every button, box and text is still a real control of Windows, so Tab, the arrows, Enter and a screen reader
// work as always. Only the paint is ours: GDI+ for the shapes and the pictures of art/, GDI for the letters.
// Setup and Uninstall are 32-bit programs: a pointer is a Longint.
const
  FontName = 'DYS-fr Lexend';                { art/font.py }
  { The window, in pixels of a screen at 100 %. The card floats on it, as in the design. }
  WindowWidth = 1020;
  WindowHeight = 610;
  CardLeft = 18;
  CardTop = 18;
  CardWidth = 976;
  CardHeight = 564;
  SceneWidth = 342;
  Left_ = 399;                               { of the texts }
  Wide = 556;
  Halo = 8;                                  { room around a control for its focus ring and its shadow }

  { The order of the drawings in art/icons.png. }
  icRight = 0; icLeft = 1; icCheck = 2; icPerson = 3; icGroup = 4; icFolder = 5; icDisk = 6; icDesktop = 7;
  icLock = 8; icEnter = 9; icRemove = 10; icInfo = 11; icClosed = 12; icOpen = 13; icNone = -1;
  IconCount = 12;
  IconSource = 96;

  pkText = 1; pkPrimary = 2; pkSecondary = 3; pkPlain = 4; pkLink = 5; pkRadio = 6; pkCheck = 7; pkProgress = 8;
  alLeftText = 0; alRightText = 2;

type
  { SHELLEXECUTEINFO and MSG of Windows. }
  TLaunch = record
    Size, Mask: LongWord;
    Wnd: HWND;
    Verb, Path, Parameters, Folder: String;
    Show: Integer;
    App, Items: Longint;
    ClassName: String;
    ClassKey, HotKey, Icon: Longint;
    Process: THandle;
  end;
  TMessage_ = record
    Wnd: HWND;
    Message, W, L, Time, X, Y: Longint;
  end;
  TBox = record
    Left, Top, Right, Bottom: Longint;
  end;
  TPair = record
    X, Y: Longint;
  end;
  TPaintJob = record
    DC, Erase: Longint;
    Area: TBox;
    Rest: array[0..9] of Longint;
  end;
  TCustomDraw = record                       { NMCUSTOMDRAW }
    From, ID, Code, Stage, DC: Longint;
    Area: TBox;
    Item, State, Extra: Longint;
  end;
  TContrast = record                         { HIGHCONTRASTW }
    Size, Flags, Scheme: Longint;
  end;
  TPlusInput = record
    Version, Debug, NoThread, NoCodecs: Longint;
  end;
  TTint = array[0..24] of Single;
  TPiece = record
    Control: TWinControl;
    Host: TSetupForm;
    Mine: Boolean;                           { False: it belongs to Inno Setup and is only dressed }
    Kind, Icon, Size, Leading, Ink, Back, Align: Integer;
    Bold, Tidy: Boolean;
    Text, Help: String;
  end;
  TLines = array of String;

function SetWindowSubclass(Wnd: HWND; Proc, ID, Data: Longint): Boolean; external 'SetWindowSubclass@comctl32.dll stdcall';
function RemoveWindowSubclass(Wnd: HWND; Proc, ID: Longint): Boolean; external 'RemoveWindowSubclass@comctl32.dll stdcall';
function DefSubclassProc(Wnd: HWND; Msg, W, L: Longint): Longint; external 'DefSubclassProc@comctl32.dll stdcall';
function BeginPaint(Wnd: HWND; var Job: TPaintJob): Longint; external 'BeginPaint@user32.dll stdcall';
function EndPaint(Wnd: HWND; var Job: TPaintJob): Boolean; external 'EndPaint@user32.dll stdcall';
function InvalidateRect(Wnd: HWND; Area, Erase: Longint): Boolean; external 'InvalidateRect@user32.dll stdcall';
function RedrawWindow(Wnd: HWND; Area, Region, Flags: Longint): Boolean; external 'RedrawWindow@user32.dll stdcall';
function GetClientRect(Wnd: HWND; var Area: TBox): Boolean; external 'GetClientRect@user32.dll stdcall';
function GetWindowRect(Wnd: HWND; var Area: TBox): Boolean; external 'GetWindowRect@user32.dll stdcall';
function ShellExecuteEx(var Launch: TLaunch): Boolean; external 'ShellExecuteExW@shell32.dll stdcall';
function WaitForSingleObject(Handle: THandle; Time: LongWord): LongWord; external 'WaitForSingleObject@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): Boolean; external 'CloseHandle@kernel32.dll stdcall';
function PeekMessage(var Message: TMessage_; Wnd: HWND; First, Last, Remove: LongWord): Boolean; external 'PeekMessageW@user32.dll stdcall';
function TranslateMessage(var Message: TMessage_): Boolean; external 'TranslateMessage@user32.dll stdcall';
function DispatchMessage(var Message: TMessage_): Longint; external 'DispatchMessageW@user32.dll stdcall';
function ShowWindow(Wnd: HWND; Command: Integer): Boolean; external 'ShowWindow@user32.dll stdcall';
function IsWindowVisible(Wnd: HWND): Boolean; external 'IsWindowVisible@user32.dll stdcall';
function ClientToScreen(Wnd: HWND; var Point: TPair): Boolean; external 'ClientToScreen@user32.dll stdcall';
function PrintWindow(Wnd: HWND; DC, Flags: Longint): Boolean; external 'PrintWindow@user32.dll stdcall';
function WorkArea(Action, Param: Longint; var Area: TBox; Flags: Longint): Boolean; external 'SystemParametersInfoW@user32.dll stdcall';
function ReadContrast(Action, Param: Longint; var Data: TContrast; Flags: Longint): Boolean; external 'SystemParametersInfoW@user32.dll stdcall';
function GetSysColor(Index: Integer): Longint; external 'GetSysColor@user32.dll stdcall';
function GetSystemMetrics(Index: Integer): Integer; external 'GetSystemMetrics@user32.dll stdcall';
function GetDC(Wnd: HWND): Longint; external 'GetDC@user32.dll stdcall';
function ReleaseDC(Wnd: HWND; DC: Longint): Integer; external 'ReleaseDC@user32.dll stdcall';
function GetDeviceCaps(DC: Longint; Index: Integer): Integer; external 'GetDeviceCaps@gdi32.dll stdcall';
function CreateCompatibleDC(DC: Longint): Longint; external 'CreateCompatibleDC@gdi32.dll stdcall';
function CreateCompatibleBitmap(DC: Longint; W, H: Integer): Longint; external 'CreateCompatibleBitmap@gdi32.dll stdcall';
function DeleteDC(DC: Longint): Boolean; external 'DeleteDC@gdi32.dll stdcall';
function SelectObject(DC, Handle: Longint): Longint; external 'SelectObject@gdi32.dll stdcall';
function DeleteObject(Handle: Longint): Boolean; external 'DeleteObject@gdi32.dll stdcall';
function BitBlt(DC: Longint; X, Y, W, H: Integer; Source: Longint; SX, SY: Integer; Mode: Longint): Boolean; external 'BitBlt@gdi32.dll stdcall';
function SetTextColor(DC, Color: Longint): Longint; external 'SetTextColor@gdi32.dll stdcall';
function SetBkMode(DC: Longint; Mode: Integer): Integer; external 'SetBkMode@gdi32.dll stdcall';
function SetTextCharacterExtra(DC: Longint; Extra: Integer): Integer; external 'SetTextCharacterExtra@gdi32.dll stdcall';
function TextOutW(DC: Longint; X, Y: Integer; Text: String; Count: Integer): Boolean; external 'TextOutW@gdi32.dll stdcall';
function MeasureText(DC: Longint; Text: String; Count: Integer; var Size: TPair): Boolean; external 'GetTextExtentPoint32W@gdi32.dll stdcall';
function AddFontResourceEx(Name: String; Flags, Reserved: Longint): Integer; external 'AddFontResourceExW@gdi32.dll stdcall';
function RemoveFontResourceEx(Name: String; Flags, Reserved: Longint): Boolean; external 'RemoveFontResourceExW@gdi32.dll stdcall';
procedure ReadCustomDraw(var Target: TCustomDraw; Source, Size: Longint); external 'RtlMoveMemory@kernel32.dll stdcall';
function SetWindowAttribute(Wnd: HWND; Attribute: Longint; var Value: Longint; Size: Longint): Longint; external 'DwmSetWindowAttribute@dwmapi.dll stdcall';
function AllowSetForegroundWindow(Process: Longint): Boolean; external 'AllowSetForegroundWindow@user32.dll stdcall';

function GdiplusStartup(var Token: Longint; var Input: TPlusInput; Output: Longint): Longint; external 'GdiplusStartup@gdiplus.dll stdcall';
procedure GdiplusShutdown(Token: Longint); external 'GdiplusShutdown@gdiplus.dll stdcall';
function GdipCreateFromHDC(DC: Longint; var G: Longint): Longint; external 'GdipCreateFromHDC@gdiplus.dll stdcall';
function GdipDeleteGraphics(G: Longint): Longint; external 'GdipDeleteGraphics@gdiplus.dll stdcall';
function GdipSetSmoothingMode(G, Mode: Longint): Longint; external 'GdipSetSmoothingMode@gdiplus.dll stdcall';
function GdipSetInterpolationMode(G, Mode: Longint): Longint; external 'GdipSetInterpolationMode@gdiplus.dll stdcall';
function GdipSetPixelOffsetMode(G, Mode: Longint): Longint; external 'GdipSetPixelOffsetMode@gdiplus.dll stdcall';
function GdipCreateSolidFill(Color: Longint; var Brush: Longint): Longint; external 'GdipCreateSolidFill@gdiplus.dll stdcall';
function GdipDeleteBrush(Brush: Longint): Longint; external 'GdipDeleteBrush@gdiplus.dll stdcall';
function GdipCreatePen1(Color: Longint; Width: Single; Units: Longint; var Pen: Longint): Longint; external 'GdipCreatePen1@gdiplus.dll stdcall';
function GdipSetPenStartCap(Pen, Cap: Longint): Longint; external 'GdipSetPenStartCap@gdiplus.dll stdcall';
function GdipSetPenEndCap(Pen, Cap: Longint): Longint; external 'GdipSetPenEndCap@gdiplus.dll stdcall';
function GdipDeletePen(Pen: Longint): Longint; external 'GdipDeletePen@gdiplus.dll stdcall';
function GdipDrawLine(G, Pen: Longint; X1, Y1, X2, Y2: Single): Longint; external 'GdipDrawLine@gdiplus.dll stdcall';
function GdipCreatePath(Mode: Longint; var Path: Longint): Longint; external 'GdipCreatePath@gdiplus.dll stdcall';
function GdipAddPathArc(Path: Longint; X, Y, W, H, Start, Sweep: Single): Longint; external 'GdipAddPathArc@gdiplus.dll stdcall';
function GdipAddPathLine(Path: Longint; X1, Y1, X2, Y2: Single): Longint; external 'GdipAddPathLine@gdiplus.dll stdcall';
function GdipClosePathFigure(Path: Longint): Longint; external 'GdipClosePathFigure@gdiplus.dll stdcall';
function GdipFillPath(G, Brush, Path: Longint): Longint; external 'GdipFillPath@gdiplus.dll stdcall';
function GdipDrawPath(G, Pen, Path: Longint): Longint; external 'GdipDrawPath@gdiplus.dll stdcall';
function GdipDeletePath(Path: Longint): Longint; external 'GdipDeletePath@gdiplus.dll stdcall';
function GdipLoadImageFromFile(Name: String; var Image: Longint): Longint; external 'GdipLoadImageFromFile@gdiplus.dll stdcall';
function GdipDisposeImage(Image: Longint): Longint; external 'GdipDisposeImage@gdiplus.dll stdcall';
function GdipGetImageWidth(Image: Longint; var Width: Longint): Longint; external 'GdipGetImageWidth@gdiplus.dll stdcall';
function GdipGetImageHeight(Image: Longint; var Height: Longint): Longint; external 'GdipGetImageHeight@gdiplus.dll stdcall';
function GdipCreateBitmapFromScan0(W, H, Stride, Format, Data: Longint; var Bitmap: Longint): Longint; external 'GdipCreateBitmapFromScan0@gdiplus.dll stdcall';
function GdipGetImageGraphicsContext(Image: Longint; var G: Longint): Longint; external 'GdipGetImageGraphicsContext@gdiplus.dll stdcall';
function GdipCreateTexture(Image, Wrap: Longint; var Texture: Longint): Longint; external 'GdipCreateTexture@gdiplus.dll stdcall';
function GdipTranslateTextureTransform(Texture: Longint; DX, DY: Single; Order: Longint): Longint; external 'GdipTranslateTextureTransform@gdiplus.dll stdcall';
function GdipCreateImageAttributes(var Attributes: Longint): Longint; external 'GdipCreateImageAttributes@gdiplus.dll stdcall';
function GdipDisposeImageAttributes(Attributes: Longint): Longint; external 'GdipDisposeImageAttributes@gdiplus.dll stdcall';
function GdipSetImageAttributesWrapMode(Attributes, Wrap, Color, Clamp: Longint): Longint; external 'GdipSetImageAttributesWrapMode@gdiplus.dll stdcall';
function GdipSetImageAttributesColorMatrix(Attributes, Kind, Enable: Longint; var Tint: TTint; Gray, Flags: Longint): Longint; external 'GdipSetImageAttributesColorMatrix@gdiplus.dll stdcall';
function GdipDrawImageRectRectI(G, Image: Longint; X, Y, W, H, SX, SY, SW, SH, Units, Attributes, Callback, Data: Longint): Longint; external 'GdipDrawImageRectRectI@gdiplus.dll stdcall';

var
  Dressed: Boolean;                          { the fonts and the pictures are loaded }
  Scale: Double;                             { pixels of the screen for each one of the design }
  HighContrast: Boolean;
  Paper, Page, Ink, Soft, Border, Line, Accent, OnAccent, Edge, Focus, Tint, Chip, ChipInk, Mint, MintInk, Shade, Sky, Rest, Logo: Integer;
  PlusToken, Paint, Ruler: Longint;          { Paint is WindowProc, Ruler a DC only to measure }
  Pieces: array of TPiece;
  Fonts: array of TFont;
  FontKeys: array of Integer;
  ImageNames: array of String;
  Images: array of Longint;
  { What is being laid out now. }
  Host: TSetupForm;
  Stage: TBitmapImage;
  Borrowed: array of HWND;                   { the controls of Inno Setup that we paint }
  Frozen: HWND;                              { the window that waits for its new screen }
  Sheet, SheetBitmap, SheetOld: Longint;     { where Stage is drawn before showing it }
  Plus: Longint;                             { its GDI+ graphics }
  Dry: Boolean;                              { the first pass only measures }
  Cursor_: Double;                           { where the next block goes, in pixels of the design }
  Title: String;                             { the heading of the last screen }

procedure DrawProgress(DC: Longint; Piece: TPiece; W, H: Integer); forward;
procedure WindowCommand(L, Code: Longint); forward;

{ --- Colours and sizes ----------------------------------------------------------------------- }

function Px(Value: Double): Integer;
begin
  Result := Round(Value * Scale);
end;

function Least(A, B: Double): Double;
begin
  if A < B then Result := A else Result := B;
end;

{ $RRGGBB, as in ui/styles/themes.css, to what each one wants. }
function Bgr(Color: Integer): Integer;
begin
  Result := ((Color and $FF) shl 16) or (Color and $FF00) or ((Color shr 16) and $FF);
end;

function Solid(Color: Integer): Longint;
begin
  Result := Color or (-16777216);            { $FF000000 }
end;

procedure ChooseColours();
var
  Contrast: TContrast;
begin
  Contrast.Size := 12;
  HighContrast := ReadContrast($42, 12, Contrast, 0) and ((Contrast.Flags and 1) <> 0);
  if HighContrast then
  begin
    { The person chose these colours in Windows: Bgr() turns them round, and here they come back. }
    Paper := Bgr(GetSysColor(5)); Ink := Bgr(GetSysColor(8));
    Accent := Bgr(GetSysColor(13)); OnAccent := Bgr(GetSysColor(14));
    Page := Paper; Tint := Paper; Chip := Paper; Mint := Paper; Sky := Paper; Shade := Paper; Rest := Paper;
    Soft := Ink; Border := Ink; Line := Ink; ChipInk := Ink; MintInk := Ink; Logo := Ink; Focus := Accent; Edge := Accent;
    Exit;
  end;
  Paper := $FFFDF6; Page := $FFF4D9; Ink := $2E145C; Soft := $584674; Line := $887298; Border := $E2D7E6;
  Accent := $5314B5; OnAccent := $FFFFFF; Edge := $340471; Focus := $0649AC;
  Tint := $F0E5FF; Chip := $EDE3FF; ChipInk := $441681; Mint := $BCF6E5; MintInk := $075748;
  Shade := $EFC46E; Sky := $FFD54C; Rest := $E7DBEE; Logo := $321065;
end;

{ The scale of Windows, or less if the window would not fit in the screen. }
procedure ChooseScale();
var
  Area: TBox;
  DC: Longint;
begin
  DC := GetDC(0);
  Scale := GetDeviceCaps(DC, 88) / 96.0;
  ReleaseDC(0, DC);
  if not WorkArea($30, 0, Area, 0) then
    Exit;
  Scale := Least(Scale, (Area.Right - Area.Left - 16) * 1.0 / WindowWidth);
  Scale := Least(Scale, (Area.Bottom - Area.Top - GetSystemMetrics(4) - 16) * 1.0 / WindowHeight);
end;

{ --- Letters --------------------------------------------------------------------------------- }

function FontOf(Size: Integer; Bold, Underlined: Boolean): TFont;
var
  I, Key: Integer;
begin
  Key := Size * 4;
  if Bold then Key := Key + 1;
  if Underlined then Key := Key + 2;
  for I := 0 to GetArrayLength(Fonts) - 1 do
    if FontKeys[I] = Key then
    begin
      Result := Fonts[I];
      Exit;
    end;
  Result := TFont.Create;
  Result.Name := FontName;
  Result.Height := -Px(Size / 10.0);
  if Bold and Underlined then Result.Style := [fsBold, fsUnderline]
  else if Bold then Result.Style := [fsBold]
  else if Underlined then Result.Style := [fsUnderline];
  I := GetArrayLength(Fonts);
  SetArrayLength(Fonts, I + 1);
  SetArrayLength(FontKeys, I + 1);
  Fonts[I] := Result;
  FontKeys[I] := Key;
end;

{ The titles go a little tighter, as in the design. }
function Tighter(Size: Integer): Integer;
begin
  Result := 0;
  if Size >= 300 then
    Result := -Px(0.8);
end;

function WidthOf(Text: String; Size: Integer; Bold: Boolean): Integer;
var
  Space: TPair;
begin
  SelectObject(Ruler, FontOf(Size, Bold, False).Handle);
  SetTextCharacterExtra(Ruler, Tighter(Size));
  MeasureText(Ruler, Text, Length(Text), Space);
  Result := Space.X;
end;

{ Breaks at the spaces and after each «\» of a path. Tidy: no word alone in the last line. }
function Wrap(Text: String; Width, Size: Integer; Bold, Tidy: Boolean): TLines;
var
  I, Start, Last, N, Cut: Integer;
  Above: String;
  Here: Boolean;
begin
  SetArrayLength(Result, 0);
  Start := 1;
  Last := 0;
  for I := 1 to Length(Text) + 1 do
  begin
    Here := I > Length(Text);
    if not Here then
      Here := (Text[I] = ' ') or ((I > 1) and (Text[I - 1] = '\'));
    if Here then
    begin
      if (Last > 0) and (WidthOf(Trim(Copy(Text, Start, I - Start)), Size, Bold) > Width) then
      begin
        N := GetArrayLength(Result);
        SetArrayLength(Result, N + 1);
        Result[N] := Trim(Copy(Text, Start, Last - Start));
        Start := Last;
      end;
      Last := I;
    end;
  end;
  N := GetArrayLength(Result);
  SetArrayLength(Result, N + 1);
  Result[N] := Trim(Copy(Text, Start, Length(Text)));
  if Tidy and (N > 0) and (Pos(' ', Result[N]) = 0) then
  begin
    Above := Result[N - 1];
    Cut := Length(Above);
    while (Cut > 0) and (Above[Cut] <> ' ') do
      Cut := Cut - 1;
    if Cut > Length(Above) div 2 then
    begin
      Result[N - 1] := Copy(Above, 1, Cut - 1);
      Result[N] := Copy(Above, Cut + 1, Length(Above)) + ' ' + Result[N];
    end;
  end;
end;

procedure Write_(DC: Longint; Text: String; X, Y, Height, Size: Integer; Bold, Underlined: Boolean; Color: Integer);
var
  Old: Longint;
  Space: TPair;
begin
  Old := SelectObject(DC, FontOf(Size, Bold, Underlined).Handle);
  SetTextCharacterExtra(DC, Tighter(Size));
  SetBkMode(DC, 1);
  SetTextColor(DC, Bgr(Color));
  MeasureText(DC, Text, Length(Text), Space);
  TextOutW(DC, X, Y + (Height - Space.Y) div 2, Text, Length(Text));
  SelectObject(DC, Old);
end;

{ --- Shapes ---------------------------------------------------------------------------------- }

function Open_(DC: Longint): Longint;
begin
  GdipCreateFromHDC(DC, Result);
  GdipSetSmoothingMode(Result, 4);
  GdipSetInterpolationMode(Result, 7);
  GdipSetPixelOffsetMode(Result, 4);
end;

function RoundPath(X, Y, W, H, R: Double): Longint;
begin
  GdipCreatePath(0, Result);
  if R * 2 > H then R := H / 2.0;
  if R < 0.5 then
  begin
    GdipAddPathLine(Result, X, Y, X + W, Y);
    GdipAddPathLine(Result, X + W, Y + H, X, Y + H);
  end
  else
  begin
    GdipAddPathArc(Result, X, Y, R * 2, R * 2, 180, 90);
    GdipAddPathArc(Result, X + W - R * 2, Y, R * 2, R * 2, 270, 90);
    GdipAddPathArc(Result, X + W - R * 2, Y + H - R * 2, R * 2, R * 2, 0, 90);
    GdipAddPathArc(Result, X, Y + H - R * 2, R * 2, R * 2, 90, 90);
  end;
  GdipClosePathFigure(Result);
end;

{ In pixels of the screen, with Alpha in the high byte of the colour. }
procedure Fill(G: Longint; X, Y, W, H, R: Double; Color: Longint);
var
  Path, Brush: Longint;
begin
  Path := RoundPath(X, Y, W, H, R);
  GdipCreateSolidFill(Color, Brush);
  GdipFillPath(G, Brush, Path);
  GdipDeleteBrush(Brush);
  GdipDeletePath(Path);
end;

{ A card: the border is drawn inwards, as in a page. }
procedure Card(G: Longint; X, Y, W, H, R, Thick: Double; Inside, Outline: Integer);
begin
  if Thick > 0 then
    Fill(G, X, Y, W, H, R, Solid(Outline));
  Fill(G, X + Thick, Y + Thick, W - Thick * 2, H - Thick * 2, R - Thick, Solid(Inside));
end;

procedure Ring(G: Longint; X, Y, W, H, R: Double);
var
  Path, Pen: Longint;
begin
  Path := RoundPath(X, Y, W, H, R);
  GdipCreatePen1(Solid(Focus), Px(3), 2, Pen);
  GdipDrawPath(G, Pen, Path);
  GdipDeletePen(Pen);
  GdipDeletePath(Path);
end;

function ImageOf(Name: String): Longint;
var
  I: Integer;
begin
  for I := 0 to GetArrayLength(Images) - 1 do
    if ImageNames[I] = Name then
    begin
      Result := Images[I];
      Exit;
    end;
  Result := 0;
  if GdipLoadImageFromFile(ExpandConstant('{tmp}\') + Name + '.png', Result) <> 0 then
    RaiseException('No picture ' + Name);
  I := GetArrayLength(Images);
  SetArrayLength(Images, I + 1);
  SetArrayLength(ImageNames, I + 1);
  Images[I] := Result;
  ImageNames[I] := Name;
end;

procedure Picture(G: Longint; Name: String; X, Y, W, H: Integer);
var
  Image, SW, SH, Attributes: Longint;
begin
  Image := ImageOf(Name);
  GdipGetImageWidth(Image, SW);
  GdipGetImageHeight(Image, SH);
  GdipCreateImageAttributes(Attributes);
  GdipSetImageAttributesWrapMode(Attributes, 3, 0, 0);          { no pale line at the edges }
  GdipDrawImageRectRectI(G, Image, X, Y, W, H, 0, 0, SW, SH, 2, Attributes, 0, 0);
  GdipDisposeImageAttributes(Attributes);
end;

procedure Icon(G: Longint; Index: Integer; X, Y, Side: Double; Color: Integer);
var
  Attributes, Shape, Brush: Longint;
  Paint_: TTint;
  I: Integer;
begin
  if Index = icNone then
    Exit;
  if Index >= icClosed then                  { the little triangle of the details }
  begin
    GdipCreatePath(0, Shape);
    if Index = icClosed then
    begin
      GdipAddPathLine(Shape, X + Side * 0.26, Y + Side * 0.27, X + Side * 0.71, Y + Side * 0.52);
      GdipAddPathLine(Shape, X + Side * 0.71, Y + Side * 0.52, X + Side * 0.26, Y + Side * 0.77);
    end
    else
    begin
      GdipAddPathLine(Shape, X + Side * 0.23, Y + Side * 0.29, X + Side * 0.75, Y + Side * 0.29);
      GdipAddPathLine(Shape, X + Side * 0.75, Y + Side * 0.29, X + Side * 0.49, Y + Side * 0.76);
    end;
    GdipClosePathFigure(Shape);
    GdipCreateSolidFill(Solid(Color), Brush);
    GdipFillPath(G, Brush, Shape);
    GdipDeleteBrush(Brush);
    GdipDeletePath(Shape);
    Exit;
  end;
  for I := 0 to 24 do
    Paint_[I] := 0;
  Paint_[0] := ((Color shr 16) and $FF) / 255.0;
  Paint_[6] := ((Color shr 8) and $FF) / 255.0;
  Paint_[12] := (Color and $FF) / 255.0;
  Paint_[18] := 1;
  Paint_[24] := 1;
  GdipCreateImageAttributes(Attributes);
  GdipSetImageAttributesColorMatrix(Attributes, 0, 1, Paint_, 0, 0);
  GdipDrawImageRectRectI(G, ImageOf('icons'), Round(X), Round(Y), Round(Side), Round(Side), Index * IconSource, 0, IconSource, IconSource, 2, Attributes, 0, 0);
  GdipDisposeImageAttributes(Attributes);
end;

{ The tick inside a box or a circle whose centre is X, Y. }
procedure Tick(G: Longint; X, Y: Double);
var
  Pen: Longint;
begin
  GdipCreatePen1(Solid(OnAccent), 3 * Scale, 2, Pen);
  GdipSetPenStartCap(Pen, 2);
  GdipSetPenEndCap(Pen, 2);
  GdipDrawLine(G, Pen, X - 4.6 * Scale, Y - 0.2 * Scale, X - 1.6 * Scale, Y + 2.9 * Scale);
  GdipDrawLine(G, Pen, X - 1.6 * Scale, Y + 2.9 * Scale, X + 4.4 * Scale, Y - 3.3 * Scale);
  GdipDeletePen(Pen);
end;

{ --- What a control looks like --------------------------------------------------------------- }

procedure DrawText(DC: Longint; Piece: TPiece; W, H: Integer);
var
  Lines: TLines;
  I, X, Y, Next: Integer;
begin
  Lines := Wrap(Piece.Text, W, Piece.Size, Piece.Bold, Piece.Tidy);
  for I := 0 to GetArrayLength(Lines) - 1 do
  begin
    Y := Px(I * Piece.Leading / 10.0);
    Next := Px((I + 1) * Piece.Leading / 10.0);
    X := 0;
    if Piece.Align = alRightText then
      X := W - WidthOf(Lines[I], Piece.Size, Piece.Bold);
    Write_(DC, Lines[I], X, Y, Next - Y, Piece.Size, Piece.Bold, False, Piece.Ink);
  end;
end;

procedure DrawControl(DC: Longint; Piece: TPiece; W, H: Integer);
var
  G, State: Longint;
  M, X, Y, Text, Side: Integer;
  Down, Radius, BoxX, BoxY: Double;
  Colour, Fore: Integer;
  Pressed, Hot, Ringed, Checked: Boolean;
  Lines: TLines;
begin
  M := Px(Halo);
  { BM_GETSTATE, and WM_QUERYUISTATE: the ring is only for the person who uses the keyboard. }
  State := SendMessage(Piece.Control.Handle, $F2, 0, 0);
  Pressed := (State and 4) <> 0;
  Hot := (State and $200) <> 0;
  Ringed := ((State and 8) <> 0) and ((SendMessage(Piece.Control.Handle, $129, 0, 0) and 1) = 0);
  Checked := SendMessage(Piece.Control.Handle, $F0, 0, 0) = 1;
  G := Open_(DC);
  Fill(G, 0, 0, W, H, 0, Solid(Piece.Back));
  W := W - M * 2;
  H := H - M * 2;
  case Piece.Kind of
    pkPrimary, pkSecondary:
      begin
        Radius := H / 2.0;
        Down := 0;
        if not Pressed then
          if Piece.Kind = pkPrimary then Down := 5 * Scale else Down := 3 * Scale;
        if Piece.Kind = pkPrimary then
        begin
          if Down > 0 then Fill(G, M, M + Down, W, H, Radius, Solid(Edge));
          Fill(G, M, M, W, H, Radius, Solid(Accent));
          Fore := OnAccent;
        end
        else
        begin
          if (Down > 0) and not HighContrast then Fill(G, M, M + Down, W, H, Radius, Solid(Border));
          Card(G, M, M, W, H, Radius, Px(2), Paper, Line);
          Fore := Ink;
        end;
      end;
    pkPlain, pkLink:
      begin
        Radius := 8 * Scale;
        Fore := Piece.Ink;
      end;
  else
    begin
      Radius := 19.5 * Scale;
      if Checked then Card(G, M, M, W, H, Radius, Px(3), Tint, Accent)
      else if Hot then Card(G, M, M, W, H, Radius, Px(2), Piece.Back, Accent)
      else Card(G, M, M, W, H, Radius, Px(2), Piece.Back, Line);
    end;
  end;
  if Ringed then
    Ring(G, M - Px(5), M - Px(5), W + Px(10), H + Px(10), Radius + Px(5));

  if Piece.Kind <= pkLink then
  begin
    { The icon and the words, centred together. «Suivant» has its arrow behind. }
    Text := WidthOf(Piece.Text, Piece.Size, True);
    Side := Px(Piece.Size * 0.128);
    X := M;
    if Piece.Icon <> icNone then
    begin
      if Piece.Kind <= pkSecondary then X := M + (W - Text - Side - Px(8.8)) div 2;
      Y := M + (H - Side) div 2;
      if Piece.Icon = icRight then
        Icon(G, Piece.Icon, X + Text + Px(8.8), Y, Side, Fore)
      else
      begin
        Icon(G, Piece.Icon, X, Y, Side, Fore);
        X := X + Side + Px(8.8);
        if Piece.Kind = pkLink then X := X - Px(8);
      end;
    end
    else if Piece.Kind <= pkSecondary then
      X := M + (W - Text) div 2;
    GdipDeleteGraphics(G);
    Write_(DC, Piece.Text, X, M, H, Piece.Size, True, Hot, Fore);
    Exit;
  end;

  { A choice: the badge and the circle, or the box to tick. }
  if Checked then Colour := Tint else Colour := Piece.Back;
  if Piece.Kind = pkRadio then
  begin
    BoxX := M + W - 33.2 * Scale;
    Text := M + Px(88.4);
    Y := M + (H - Px(50.4)) div 2;
    if Checked then
    begin
      Fill(G, M + Px(21.2), Y, Px(50.4), Px(50.4), Px(50.4), Solid(Accent));
      Fore := OnAccent;
    end
    else if Piece.Icon = icGroup then
    begin
      Fill(G, M + Px(21.2), Y, Px(50.4), Px(50.4), Px(50.4), Solid(Mint));
      Fore := MintInk;
    end
    else
    begin
      Fill(G, M + Px(21.2), Y, Px(50.4), Px(50.4), Px(50.4), Solid(Chip));
      Fore := ChipInk;
    end;
    Icon(G, Piece.Icon, M + Px(21.2) + Px(10.95), Y + Px(10.95), Px(28.5), Fore);
    Radius := 12 * Scale;
  end
  else
  begin
    BoxX := M + 33.2 * Scale;
    Text := M + Px(62);
    Radius := 6.7 * Scale;
  end;
  BoxY := M + H / 2.0;
  if Checked then
  begin
    Fill(G, BoxX - 12 * Scale, BoxY - 12 * Scale, 24 * Scale, 24 * Scale, Radius, Solid(Accent));
    Tick(G, BoxX, BoxY);
  end
  else
    Card(G, BoxX - 12 * Scale, BoxY - 12 * Scale, 24 * Scale, 24 * Scale, Radius, 2 * Scale, Paper, Line);
  GdipDeleteGraphics(G);

  if Piece.Help = '' then
  begin
    Write_(DC, Piece.Text, Text, M, H, 179, True, False, Ink);
    Exit;
  end;
  Y := M + Px(19.4);
  Write_(DC, Piece.Text, Text, Y, Px(24.4), 179, True, False, Ink);
  Y := Y + Px(28.1);
  Lines := Wrap(Piece.Help, W - Px(88.4 + 62), 155, False, True);
  for X := 0 to GetArrayLength(Lines) - 1 do
    Write_(DC, Lines[X], Text, Y + Px(23 * X), Px(23), 155, False, False, Soft);
end;

{ --- Between Windows and the drawings -------------------------------------------------------- }

function PieceOf(Wnd: Longint): Integer;
var
  I: Integer;
begin
  Result := -1;
  for I := 0 to GetArrayLength(Pieces) - 1 do
    if (Pieces[I].Control <> nil) and (Pieces[I].Control.Handle = Wnd) then
    begin
      Result := I;
      Exit;
    end;
end;

procedure DrawPiece(Wnd: HWND; Target, Index: Longint);
var
  Area: TBox;
  DC, Bitmap, Old, G: Longint;
begin
  GetClientRect(Wnd, Area);
  if (Area.Right <= 0) or (Area.Bottom <= 0) then
    Exit;
  { Whole and at once, so that nothing blinks. }
  DC := CreateCompatibleDC(Target);
  Bitmap := CreateCompatibleBitmap(Target, Area.Right, Area.Bottom);
  Old := SelectObject(DC, Bitmap);
  G := Open_(DC);
  Fill(G, 0, 0, Area.Right, Area.Bottom, 0, Solid(Pieces[Index].Back));
  GdipDeleteGraphics(G);
  case Pieces[Index].Kind of
    pkProgress: DrawProgress(DC, Pieces[Index], Area.Right, Area.Bottom);
    pkText: DrawText(DC, Pieces[Index], Area.Right, Area.Bottom);
  else
    DrawControl(DC, Pieces[Index], Area.Right, Area.Bottom);
  end;
  BitBlt(Target, 0, 0, Area.Right, Area.Bottom, DC, 0, 0, $CC0020);
  SelectObject(DC, Old);
  DeleteObject(Bitmap);
  DeleteDC(DC);
end;

function IsBorrowed(Wnd: HWND): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 0 to GetArrayLength(Borrowed) - 1 do
    if Borrowed[I] = Wnd then
      Result := True;
end;

{ Every control paints here, always: if Windows did it even once, its square button would stay until the mouse
  goes over it. A button also paints outside WM_PAINT, when it changes, and then it asks its window (WM_NOTIFY). }
function WindowProc(Wnd: HWND; Msg, W, L, ID, Data: Longint): Longint;
var
  Job: TPaintJob;
  Draw: TCustomDraw;
  Index: Integer;
begin
  if Msg = $4E then
  begin
    ReadCustomDraw(Draw, L, 12);
    if Draw.Code = -12 then
    begin
      Index := PieceOf(Draw.From);
      if (Index >= 0) or IsBorrowed(Draw.From) then
      begin
        ReadCustomDraw(Draw, L, 48);
        { The first question is about the background: drawn there, Windows has painted nothing yet. }
        if ((Draw.Stage = 1) or (Draw.Stage = 3)) and (Index >= 0) then
          DrawPiece(Draw.From, Draw.DC, Index);
        Result := 4;
        Exit;
      end;
    end;
  end
  else if Data = 1 then                      { painted }
  begin
    if Msg = $14 then
    begin
      Result := 1;
      Exit;
    end;
    if (Msg = $F) or (Msg = $318) then
    begin
      Index := PieceOf(Wnd);                 { -1: a button of Inno Setup, between two screens }
      if Msg = $F then
      begin
        BeginPaint(Wnd, Job);
        if Index >= 0 then
          DrawPiece(Wnd, Job.DC, Index);
        EndPaint(Wnd, Job);
      end
      else if Index >= 0 then
        DrawPiece(Wnd, W, Index);
      Result := 0;
      Exit;
    end;
  end
  else if Msg = 2 then                       { this window ends, with all its controls }
    for Index := 0 to GetArrayLength(Pieces) - 1 do
      if (Pieces[Index].Control <> nil) and (Pieces[Index].Host.Handle = Wnd) then
        Pieces[Index].Control := nil;
  if (Msg = $111) and (Data = 0) and (L <> 0) then
    WindowCommand(L, (W shr 16) and $FFFF);
  if Msg = $82 then
    RemoveWindowSubclass(Wnd, Paint, 1);
  Result := DefSubclassProc(Wnd, Msg, W, L);
end;

procedure Listen(Control: TWinControl; Painted: Boolean);
begin
  SetWindowSubclass(Control.Handle, Paint, 1, Ord(Painted));
end;

{ --- Laying out: every procedure moves Cursor_ down. Sizes of letters come in tenths of a pixel. }

function AddPiece(Control: TWinControl; Kind: Integer; Text: String): Integer;
begin
  Result := GetArrayLength(Pieces);
  SetArrayLength(Pieces, Result + 1);
  Pieces[Result].Control := Control;
  Pieces[Result].Host := Host;
  Pieces[Result].Mine := True;
  Pieces[Result].Kind := Kind;
  Pieces[Result].Text := Text;
  Pieces[Result].Icon := icNone;
  Pieces[Result].Size := 160;
  Pieces[Result].Bold := True;
  Pieces[Result].Ink := Ink;
  Pieces[Result].Back := Paper;
end;

{ A button of Inno Setup that we paint. It stays painted by us until UnloadLook. }
procedure Borrow(Control: TWinControl);
var
  N: Integer;
begin
  if IsBorrowed(Control.Handle) then
    Exit;
  N := GetArrayLength(Borrowed);
  SetArrayLength(Borrowed, N + 1);
  Borrowed[N] := Control.Handle;
end;

{ Takes away the controls of the last screen. The ones of Inno Setup stay. }
procedure Clear(Form: TSetupForm);
var
  I, N: Integer;
  Old: TWinControl;
begin
  N := 0;
  for I := 0 to GetArrayLength(Pieces) - 1 do
    if Pieces[I].Host = Form then
    begin
      Old := Pieces[I].Control;
      Pieces[I].Control := nil;
      if Pieces[I].Mine then
        Old.Free;
    end
    else
    begin
      Pieces[N] := Pieces[I];
      N := N + 1;
    end;
  SetArrayLength(Pieces, N);
end;

{ Returns the height, in pixels of the design. }
function TextBox(Text: String; X, Y, W: Double; Size: Integer; Bold: Boolean; Leading, Fore, Back: Integer; Tidy: Boolean): Double;
var
  Label_: TNewStaticText;
  I: Integer;
begin
  Result := GetArrayLength(Wrap(Text, Px(W), Size, Bold, Tidy)) * Leading / 10.0;
  if Dry then
    Exit;
  Label_ := TNewStaticText.Create(Host);
  Label_.Parent := Host;
  Label_.AutoSize := False;
  Label_.WordWrap := True;
  Label_.ShowAccelChar := False;
  Label_.Caption := Text;
  Label_.SetBounds(Px(X), Px(Y), Px(W), Px(Result) + 1);
  I := AddPiece(Label_, pkText, Text);
  Pieces[I].Size := Size;
  Pieces[I].Bold := Bold;
  Pieces[I].Leading := Leading;
  Pieces[I].Ink := Fore;
  Pieces[I].Back := Back;
  Pieces[I].Tidy := Tidy;
  Listen(Label_, True);
end;

procedure Heading(Text: String);
begin
  Title := Text;
  Cursor_ := Cursor_ + TextBox(Text, Left_, Cursor_, Wide, 320, True, 410, Ink, Paper, True) + 19.5;
end;

procedure Paragraph(Text: String);
begin
  Cursor_ := Cursor_ + TextBox(Text, Left_, Cursor_, 505, 170, False, 263, Soft, Paper, True) + 19.8;
end;

{ Bold: the end of the text that goes in bold, or ''. }
procedure Note(Symbol: Integer; Text, Bold: String; Good: Boolean);
var
  H: Double;
  Inside, Fore: Integer;
begin
  Inside := Tint;
  Fore := Ink;
  if Good then
  begin
    Inside := Mint;
    Fore := MintInk;
  end;
  H := TextBox(Text, Left_ + 48, Cursor_ + 14.9, Wide - 64, 160, False, 248, Fore, Inside, False);
  if not Dry then
  begin
    if Bold <> '' then
      TextBox(Bold, Left_ + 48 + (WidthOf(Text, 160, False) + Px(5)) / Scale, Cursor_ + 14.9, 200, 160, True, 248, Fore, Inside, False);
    if HighContrast then
      Card(Plus, Px(Left_), Px(Cursor_), Px(Wide), Px(H + 29.8), Px(16), Px(2), Inside, Border)
    else
      Fill(Plus, Px(Left_), Px(Cursor_), Px(Wide), Px(H + 29.8), Px(16), Solid(Inside));
    Icon(Plus, Symbol, Px(Left_ + 16), Px(Cursor_ + 17), Px(20.5), Fore);
  end;
  Cursor_ := Cursor_ + H + 29.8 + 19.8;
end;

procedure DressControl(Control: TWinControl; Kind, Symbol: Integer; Text, Help: String; X, Y, W, H: Double; Mine: Boolean);
var
  I: Integer;
begin
  Control.SetBounds(Px(X) - Px(Halo), Px(Y) - Px(Halo), Px(W) + Px(Halo) * 2, Px(H) + Px(Halo) * 2);
  Control.Cursor := crHand;
  I := AddPiece(Control, Kind, Text);
  Pieces[I].Icon := Symbol;
  Pieces[I].Help := Help;
  Pieces[I].Mine := Mine;
  if Kind = pkPrimary then Pieces[I].Size := 173;
  if Kind = pkPlain then Pieces[I].Ink := Soft;
  if Kind = pkLink then Pieces[I].Ink := Accent;
  if not Mine then Borrow(Control);
  Listen(Control, True);
  InvalidateRect(Control.Handle, 0, 0);
end;

function Choice(Symbol: Integer; Text, Help: String; Chosen: Boolean): TNewRadioButton;
var
  H: Double;
begin
  H := 90 + 23 * (GetArrayLength(Wrap(Help, Px(Wide - 88.4 - 62), 155, False, True)) - 1);
  if not Dry then
  begin
    Result := TNewRadioButton.Create(Host);
    Result.Parent := Host;
    Result.Caption := Text + '. ' + Help;
    DressControl(Result, pkRadio, Symbol, Text, Help, Left_, Cursor_, Wide, H, True);
    Result.Checked := Chosen;
  end;
  Cursor_ := Cursor_ + H + 15;
end;

function Box(Text: String; Ticked: Boolean): TNewCheckBox;
begin
  if not Dry then
  begin
    Result := TNewCheckBox.Create(Host);
    Result.Parent := Host;
    Result.Caption := Text;
    DressControl(Result, pkCheck, icNone, Text, '', Left_, Cursor_, Wide, 63, True);
    Result.Checked := Ticked;
  end;
  Cursor_ := Cursor_ + 63 + 19.8;
end;

{ The buttons of the foot, from right to left. Returns where the next one ends. }
function FootButton(Button: TNewButton; Kind, Symbol: Integer; Text: String; Right, Y: Double; Mine: Boolean): Double;
var
  W: Double;
  Size: Integer;
begin
  if Kind = pkPrimary then Size := 173 else Size := 160;
  W := WidthOf(Text, Size, True) / Scale;
  if Symbol <> icNone then W := W + Size * 0.128 + 8.8;
  if Kind = pkPrimary then W := W + 55.2 else W := W + 40.8;
  Button.Caption := Text;
  DressControl(Button, Kind, Symbol, Text, '', Right - W, Y, W, 50, Mine);
  Result := Right - W - 14.4;
end;

procedure CancelLink(Button: TNewButton; Text: String; Mine: Boolean);
begin
  Button.Caption := Text;
  DressControl(Button, pkPlain, icNone, Text, '', Left_ + 4, 500, WidthOf(Text, 160, True) / Scale + 1, 50, Mine);
end;

function NewButton(Text: String): TNewButton;
begin
  Result := TNewButton.Create(Host);
  Result.Parent := Host;
  Result.Caption := Text;
end;

{ --- The window ------------------------------------------------------------------------------ }

{ Placed: at Left, Top; if not, in the middle of the screen. }
procedure DressWindow(Form: TSetupForm; Placed: Boolean; Left, Top: Integer);
var
  Value: Longint;
begin
  Form.BorderStyle := bsSingle;
  Form.BorderIcons := [biSystemMenu, biMinimize];
  Form.Color := Bgr(Page);
  Form.ClientWidth := Px(WindowWidth);
  Form.ClientHeight := Px(WindowHeight);
  if Placed then
  begin
    Form.CenterOnShow := False;
    Form.Position := poDesigned;
    Form.Left := Left;
    Form.Top := Top;
  end;
  if HighContrast then
    Exit;
  { At the end: the changes above make another window. Windows 11 also takes the colour of the title bar; Windows 10 says no and nothing happens. }
  Value := Bgr(Page);
  SetWindowAttribute(Form.Handle, 35, Value, 4);
  SetWindowAttribute(Form.Handle, 34, Value, 4);
  Value := Bgr(Ink);
  SetWindowAttribute(Form.Handle, 36, Value, 4);
end;

{ Begins a screen: the page, its card and Minou. Scene is a file of art/. }
{ From here to Thaw nothing changes in the window: the new screen comes whole, at once. }
procedure Freeze(Form: TSetupForm);
begin
  if not IsWindowVisible(Form.Handle) then
    Exit;
  Frozen := Form.Handle;
  SendMessage(Frozen, $B, 0, 0);
end;

procedure Thaw();
begin
  if Frozen = 0 then
    Exit;
  SendMessage(Frozen, $B, 1, 0);
  RedrawWindow(Frozen, 0, 0, $1 or $80 or $100);
  Frozen := 0;
end;

procedure OpenStage(Form: TSetupForm; var Canvas_: TBitmapImage);
var
  DC: Longint;
begin
  Host := Form;
  if Canvas_ = nil then
  begin
    Canvas_ := TBitmapImage.Create(Form);
    Canvas_.Parent := Form;
    Canvas_.SetBounds(0, 0, Form.ClientWidth, Form.ClientHeight);
    Canvas_.Bitmap.Width := Form.ClientWidth;
    Canvas_.Bitmap.Height := Form.ClientHeight;
  end;
  Stage := Canvas_;
  { A sheet apart: the DC of a VCL bitmap is lost as soon as any control receives a message. }
  DC := GetDC(0);
  Sheet := CreateCompatibleDC(DC);
  SheetBitmap := CreateCompatibleBitmap(DC, Stage.Width, Stage.Height);
  ReleaseDC(0, DC);
  SheetOld := SelectObject(Sheet, SheetBitmap);
  Plus := Open_(Sheet);
end;

procedure CloseStage();
begin
  GdipDeleteGraphics(Plus);
  BitBlt(Stage.Bitmap.Canvas.Handle, 0, 0, Stage.Width, Stage.Height, Sheet, 0, 0, $CC0020);
  SelectObject(Sheet, SheetOld);
  DeleteObject(SheetBitmap);
  DeleteDC(Sheet);
  Stage.Invalidate;
end;

procedure DrawCard(Scene: String);
var
  W, H, Top, Bitmap, G, Brush, Path: Longint;
begin
  Fill(Plus, 0, 0, Stage.Width, Stage.Height, 0, Solid(Page));
  W := Px(CardWidth);
  H := Px(CardHeight);
  { All the card in one picture, and then its rounded shape filled with it: the corners come out smooth. }
  GdipCreateBitmapFromScan0(W, H, 0, 2498570, 0, Bitmap);
  GdipGetImageGraphicsContext(Bitmap, G);
  GdipSetInterpolationMode(G, 7);
  GdipSetPixelOffsetMode(G, 4);
  Fill(G, 0, 0, W, H, 0, Solid(Paper));
  Fill(G, 0, 0, Px(SceneWidth), H, 0, Solid(Sky));
  Top := H - Px(SceneWidth * 460 / 360.0);
  if not HighContrast then
    Picture(G, 'city', 0, Top, Px(SceneWidth), H - Top);
  Picture(G, Scene, 0, Top, Px(SceneWidth), H - Top);
  Picture(G, 'logo', Px(30), Px(28), Px(51.2), Px(51.2));
  GdipDeleteGraphics(G);
  if HighContrast then
    Fill(Plus, Px(CardLeft) - Px(2), Px(CardTop) - Px(2), W + Px(2) * 2, H + Px(2) * 2, Px(32), Solid(Border))
  else
    Fill(Plus, Px(CardLeft + 7.7), Px(CardTop + 9.6), W, H, Px(30.4), Solid(Shade));
  GdipCreateTexture(Bitmap, 4, Brush);
  GdipTranslateTextureTransform(Brush, Px(CardLeft), Px(CardTop), 0);
  Path := RoundPath(Px(CardLeft), Px(CardTop), W, H, Px(30.4));
  GdipFillPath(Plus, Brush, Path);
  GdipDeletePath(Path);
  GdipDeleteBrush(Brush);
  GdipDisposeImage(Bitmap);
  GdipDeleteGraphics(Plus);
  Write_(Sheet, 'DYS-fr', Px(108), Px(46), Px(51.2), 304, True, False, Logo);
  Plus := Open_(Sheet);
end;

{ «Installation | Étape 2 sur 4», with its four bars. Step 0: without them. }
procedure DrawHeader(Kind: String; Step, Steps: Integer);
var
  I: Integer;
  X, W: Double;
begin
  W := WidthOf(Kind, 165, True) / Scale + 2;
  TextBox(Kind, Left_, 45.5, W, 165, True, 255, Accent, Paper, False);
  if Step = 0 then
    Exit;
  Fill(Plus, Px(Left_ + W + 9.5), Px(46.5), Px(2), Px(24), 0, Solid(Border));
  TextBox(Format('Étape %d sur %d', [Step, Steps]), Left_ + W + 23, 45.5, 200, 154, False, 255, Soft, Paper, False);
  W := (Wide - 8.3 * (Steps - 1)) / Steps;
  for I := 1 to Steps do
  begin
    X := Left_ + (W + 8.3) * (I - 1);
    if I <= Step then
      Fill(Plus, Px(X), Px(91), Px(W), Px(7.8), Px(4), Solid(Accent))
    else if HighContrast then
      Card(Plus, Px(X), Px(91), Px(W), Px(7.8), Px(4), 1, Rest, Border)
    else
      Fill(Plus, Px(X), Px(91), Px(W), Px(7.8), Px(4), Solid(Rest));
  end;
end;

procedure DrawFoot();
begin
  Fill(Plus, Px(Left_), Px(476), Px(Wide), Px(2), 0, Solid(Border));
end;

{ Puts what was measured in the first pass in the middle of the room it has. }
procedure Centre(Step: Integer; Foot: Boolean);
var
  Top, Bottom: Double;
begin
  Top := 103.6;
  Bottom := 514;
  if Step > 0 then Top := 130;
  if Foot then Bottom := 440;
  Cursor_ := (Top + Bottom - (Cursor_ - 19.8)) / 2;
end;

{ --- Loading and leaving --------------------------------------------------------------------- }

{ The files must already be in the temporary folder. }
function LoadLook(): Boolean;
var
  Input: TPlusInput;
  DC: Longint;
begin
  Result := False;
  Dressed := False;
  try
    Input.Version := 1;
    if GdiplusStartup(PlusToken, Input, 0) <> 0 then
      Exit;
    if (AddFontResourceEx(ExpandConstant('{tmp}\Lexend-Regular.ttf'), $10, 0) = 0) or
       (AddFontResourceEx(ExpandConstant('{tmp}\Lexend-Bold.ttf'), $10, 0) = 0) then
      Exit;
    ImageOf('city');
    ImageOf('icons');
    DC := GetDC(0);
    Ruler := CreateCompatibleDC(DC);
    ReleaseDC(0, DC);
    Paint := CreateCallback(@WindowProc);
    ChooseColours();
    ChooseScale();
    Dressed := True;
    Result := True;
  except
    { A window without drawings still installs. }
    Log('The windows stay as Inno Setup draws them: ' + GetExceptionMessage);
  end;
end;

procedure UnloadLook();
var
  I: Integer;
begin
  if PlusToken = 0 then
    Exit;
  { Nothing may call this script once it is gone. }
  for I := 0 to GetArrayLength(Borrowed) - 1 do
    RemoveWindowSubclass(Borrowed[I], Paint, 1);
  SetArrayLength(Borrowed, 0);
  for I := 0 to GetArrayLength(Pieces) - 1 do
    if Pieces[I].Control <> nil then
      RemoveWindowSubclass(Pieces[I].Control.Handle, Paint, 1);
  SetArrayLength(Pieces, 0);
  for I := 0 to GetArrayLength(Images) - 1 do
    GdipDisposeImage(Images[I]);
  SetArrayLength(Images, 0);
  if Ruler <> 0 then
    DeleteDC(Ruler);
  Ruler := 0;
  RemoveFontResourceEx(ExpandConstant('{tmp}\Lexend-Regular.ttf'), $10, 0);
  RemoveFontResourceEx(ExpandConstant('{tmp}\Lexend-Bold.ttf'), $10, 0);
  GdiplusShutdown(PlusToken);
  PlusToken := 0;
end;
