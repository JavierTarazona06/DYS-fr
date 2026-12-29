[Code]
// What each window of the installer and of the uninstaller says. How it is drawn is in look.iss.
// The order of the pages, the copy of the files and the uninstall log are still the ones of Inno Setup.
const
  PersonalData = 'tes réglages, ton dictionnaire et les modèles d’IA téléchargés';

var
  AccountPage: TWizardPage;
  ForMe, ForAll: TNewRadioButton;
  Shortcut, LaunchNow: TNewCheckBox;
  WantsShortcut, WantsLaunch, ShowDetails, Leaving: Boolean;
  WizardStage: TBitmapImage;
  Bar: TNewProgressBar;
  InnoNext: TNotifyEvent;
  PercentText, TaskText, DetailsText: TNewStaticText;
  Percent: Integer;
  PathError: String;
  Placed, DataKept, Accepted: Boolean;                 { the uninstaller: its windows open where the last one was }
  PlaceLeft, PlaceTop, LeavingKind: Integer;
  KeepChoice: TNewRadioButton;

{ --- Small things ---------------------------------------------------------------------------- }

function HasParameter(const Value: String): Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), Value) = 0 then
      Result := True;
end;

{ Changes the words of a text that is already on the screen. }
procedure Say(Target: TNewStaticText; Text: String);
var
  I: Integer;
begin
  if Target = nil then
    Exit;
  I := PieceOf(Target.Handle);
  if (I < 0) or (Pieces[I].Text = Text) then
    Exit;
  Pieces[I].Text := Text;
  Target.Caption := Text;
  InvalidateRect(Target.Handle, 0, 0);
end;

function LastText(): TNewStaticText;
begin
  Result := TNewStaticText(Pieces[GetArrayLength(Pieces) - 1].Control);
end;

{ --- A question over the window --------------------------------------------------------------- }

{ Like the design: the window darkens and the question appears in the middle. True: the person chose Accept.
  The safe answer is Decline: it has the focus, and it is also what Escape and Enter do. }
function Ask(Owner: TSetupForm; Question, Text, Accept, Decline: String): Boolean;
var
  Form: TSetupForm;
  Back: TBitmapImage;
  Yes, No: TNewButton;
  OldHost: TSetupForm;
  OldStage: TBitmapImage;
  Area: TBox;
  Inner: TPair;
  X, Y, H: Double;
  Pass: Integer;
begin
  OldHost := Host;
  OldStage := Stage;
  Back := nil;
  Form := CreateCustomForm(Px(WindowWidth), Px(WindowHeight), False, False);
  try
    GetWindowRect(Owner.Handle, Area);
    Form.BorderStyle := bsNone;
    Form.Caption := Question;
    Form.Color := Bgr(Page);
    Form.ClientWidth := Owner.ClientWidth;
    Form.ClientHeight := Owner.ClientHeight;
    Form.CenterOnShow := False;
    Form.Position := poDesigned;
    Inner.X := 0;
    Inner.Y := 0;
    ClientToScreen(Owner.Handle, Inner);
    Form.Left := Inner.X;
    Form.Top := Inner.Y;
    OpenStage(Form, Back);
    GdipDeleteGraphics(Plus);
    PrintWindow(Owner.Handle, Sheet, 3);
    Plus := Open_(Sheet);
    if not HighContrast then
      Fill(Plus, 0, 0, Stage.Width, Stage.Height, 0, 1796082758);       { rgb(30 12 70 / .42) }
    X := (WindowWidth - 504) / 2;
    H := 0;
    for Pass := 1 to 2 do
    begin
      Dry := Pass = 1;
      if not Dry then
      begin
        Fill(Plus, Px(X + 7), Px(Y + 8), Px(504), Px(H), Px(25.6), Solid(Shade));
        Card(Plus, Px(X), Px(Y), Px(504), Px(H), Px(25.6), Px(2), Paper, Ink);
      end;
      Cursor_ := Y + 26;
      Cursor_ := Cursor_ + TextBox(Question, X + 26.8, Cursor_, 450, 220, True, 300, Ink, Paper, True) + 16;
      Cursor_ := Cursor_ + TextBox(Text, X + 26.8, Cursor_, 450, 160, False, 248, Ink, Paper, True) + 24;
      if Dry then
      begin
        H := Cursor_ - Y + 50 + 29;
        Y := (WindowHeight - H) / 2;
      end;
    end;
    No := NewButton(Decline);
    No.ModalResult := mrCancel;
    No.Default := True;
    No.Cancel := True;
    Yes := NewButton(Accept);
    Yes.ModalResult := mrOk;
    X := FootButton(No, pkPrimary, icNone, Decline, X + 504 - 26.8, Cursor_, True);
    FootButton(Yes, pkSecondary, icNone, Accept, X - 1.6, Cursor_, True);
    Yes.TabOrder := 0;
    Form.ActiveControl := No;
    Listen(Form, False);
    CloseStage();
    Result := Form.ShowModal = mrOk;
  finally
    Clear(Form);
    RemoveWindowSubclass(Form.Handle, Paint, 1);
    Form.Free;
    Host := OldHost;
    Stage := OldStage;
  end;
end;

{ The same question, in a box of Windows if there are no drawings. }
function AskOrBox(Question, Text, Accept, Decline: String): Boolean;
begin
  if Dressed then
    Result := Ask(WizardForm, Question, Text, Accept, Decline)
  else
    Result := MsgBox(Question + #13#10 + #13#10 + Text, mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
end;

{ --- The progress, the same for both --------------------------------------------------------- }

procedure DrawProgress(DC: Longint; Piece: TPiece; W, H: Integer);
var
  G: Longint;
  Now_: Integer;
  Part: Double;
begin
  Part := 0;
  if Bar.Max > Bar.Min then
    Part := (Bar.Position - Bar.Min) * 1.0 / (Bar.Max - Bar.Min);   { two whole numbers would give a whole one }
  G := Open_(DC);
  Card(G, 0, 0, W, H, H / 2.0, Px(2), Paper, Ink);
  if Part > 0 then
  begin
    W := Px(4) + Round((W - Px(4)) * Part);
    if W < H then W := H;                    { a circle at least, so that it stays round }
    Fill(G, Px(2), Px(2), W - Px(4), H - Px(4), H / 2.0, Solid(Accent));
  end;
  GdipDeleteGraphics(G);
  Now_ := Round(Part * 100);
  if Now_ <> Percent then
  begin
    Percent := Now_;
    Say(PercentText, Format('%d %%', [Percent]));
  end;
end;

procedure ProgressBlock(Task: String; Real: TNewProgressBar);
var
  I: Integer;
begin
  if not Dry then
  begin
    TextBox(Task, Left_, Cursor_ + 3, 430, 160, True, 268, Ink, Paper, False);
    TaskText := LastText();
    TextBox(Format('%d %%', [Percent]), Left_ + Wide - 90, Cursor_, 90, 197, True, 305, Accent, Paper, False);
    PercentText := LastText();
    I := GetArrayLength(Pieces) - 1;
    Pieces[I].Align := alRightText;
    Bar := Real;
    Bar.Parent := Host;
    Bar.SetBounds(Px(Left_), Px(Cursor_ + 39.8), Px(Wide), Px(22.4));
    I := AddPiece(Bar, pkProgress, '');
    Pieces[I].Mine := False;
    Borrow(Bar);
    Listen(Bar, True);
  end;
  Cursor_ := Cursor_ + 39.8 + 22.4 + 19.8;
end;

{ --- The pages of the installer -------------------------------------------------------------- }

procedure BuildWizard(); forward;
procedure CheckFolder(Sender: TObject); forward;

function UninstallKey(): String;
begin
  Result := 'Software\Microsoft\Windows\CurrentVersion\Uninstall\' + Copy('{#ProductId}', 2, 100) + '_is1';
end;

function AllUsersBefore(): Boolean;
begin
  Result := RegKeyExists(HKLM64, UninstallKey());
end;

function ForMeBefore(): Boolean;
begin
  Result := RegKeyExists(HKCU, UninstallKey());
end;

{ The window that asked for an administrator, when this Setup continues for it. }
function CallerWindow(): Longint;
begin
  Result := StrToIntDef(ExpandConstant('{param:CONTINUE|0}'), 0);
end;

{ The field of the folder is drawn on the page; Windows only keeps the letters. }
procedure DrawField(G: Longint; Focused: Boolean);
var
  X, Y: Integer;
begin
  X := WizardForm.DirEdit.Left - Px(14);
  Y := WizardForm.DirEdit.Top + WizardForm.DirEdit.Height div 2 - Px(26);
  Fill(G, X - Px(8), Y - Px(8), Px(386 + 16), Px(52 + 16), 0, Solid(Paper));
  if Focused then
    Card(G, X, Y, Px(386), Px(52), Px(14.4), Px(3), Paper, Accent)
  else
    Card(G, X, Y, Px(386), Px(52), Px(14.4), Px(2), Paper, Line);
end;

{ An edit box tells its window when the focus comes ($100) and goes ($200). }
procedure WindowCommand(L, Code: Longint);
var
  G: Longint;
begin
  if IsUninstaller() or ((Code <> $100) and (Code <> $200)) then
    Exit;
  if (WizardForm.CurPageID = wpSelectDir) and WizardForm.DirEdit.Visible and (L = WizardForm.DirEdit.Handle) then
  begin
    G := Open_(WizardStage.Bitmap.Canvas.Handle);
    DrawField(G, Code = $100);
    GdipDeleteGraphics(G);
    WizardStage.Invalidate;
  end;
end;

procedure ToggleDetails(Sender: TObject);
begin
  ShowDetails := not ShowDetails;
  BuildWizard();
end;

{ «Espace nécessaire : 220,5 Mo», already in the words of [Messages]. }
procedure SpaceNote();
var
  Text: String;
  I: Integer;
begin
  Text := WizardForm.DiskSpaceLabel.Caption;
  StringChangeEx(Text, '.', ',', True);
  I := Pos(' : ', Text);
  Note(icDisk, Copy(Text, 1, I + 1), Copy(Text, I + 3, Length(Text)), False);
end;

procedure FolderBlock();
var
  Edit: TNewPathEdit;
  Size: Integer;
begin
  Paragraph('Garde le dossier proposé ou choisis-en un autre.');
  if not Dry then
  begin
    TextBox('Dossier de destination', Left_, Cursor_, 380, 160, True, 248, Ink, Paper, False);
    Edit := WizardForm.DirEdit;
    Edit.Parent := WizardForm;
    Edit.BorderStyle := bsNone;
    Edit.AutoSize := False;
    Edit.Color := Bgr(Paper);
    { The usual folder fits whole; a longer one is read in the summary. }
    Size := 160;
    while (Size > 140) and (WidthOf(Edit.Text, Size, False) > Px(354)) do
      Size := Size - 5;
    Edit.Font := FontOf(Size, False, False);
    Edit.Font.Color := Bgr(Ink);
    Edit.SetBounds(Px(Left_ + 14), Px(Cursor_ + 36 + 14), Px(386 - 28), Px(24));
    Edit.Visible := True;
    DrawField(Plus, Edit.Focused);
    WizardForm.DirBrowseButton.Parent := WizardForm;
    WizardForm.DirBrowseButton.Visible := True;
    FootButton(WizardForm.DirBrowseButton, pkSecondary, icFolder, 'Parcourir…', Left_ + Wide, Cursor_ + 37, False);
  end;
  Cursor_ := Cursor_ + 36 + 52 + 19.8;
  if PathError <> '' then
    Cursor_ := Cursor_ - 8 + TextBox(PathError, Left_, Cursor_ - 8, Wide, 160, True, 248, ChipInk, Paper, False) + 19.8;
  SpaceNote();
end;

procedure SummaryRow(Symbol, Row: Integer; Title, Text: String; Top: Double);
var
  H: Double;
begin
  H := TextBox(Text, Left_ + 57, Cursor_ + 35.5, Wide - 77, 160, True, 248, Ink, Paper, False);
  if not Dry then
  begin
    if Row > 1 then
      Fill(Plus, Px(Left_ + 20.4), Px(Cursor_), Px(Wide - 40.8), Px(2), 0, Solid(Border));
    Icon(Plus, Symbol, Px(Left_ + 20.4), Px(Cursor_ + 14), Px(20.8), Accent);
    TextBox(Title, Left_ + 57, Cursor_ + 11.9, 300, 152, False, 236, Soft, Paper, False);
  end;
  Cursor_ := Cursor_ + 35.5 + H + 12.8;
end;

procedure SummaryBlock();
var
  Top, H: Double;
  Lines: Integer;
  Who, Icon_: String;
begin
  Top := Cursor_;
  if not Dry then
  begin
    Lines := GetArrayLength(Wrap(WizardForm.DirEdit.Text, Px(Wide - 77), 160, True, False));
    H := 3 * 73.1 + (Lines - 1) * 24.8 + 2;
    Card(Plus, Px(Left_), Px(Top), Px(Wide), Px(H), Px(18.4), Px(2), Paper, Border);
  end;
  if IsAdminInstallMode() then
    SummaryRow(icGroup, 1, 'Installation', 'Tous les comptes Windows', Top)
  else
    SummaryRow(icPerson, 1, 'Installation', 'Mon compte uniquement', Top);
  SummaryRow(icFolder, 2, 'Dossier', WizardForm.DirEdit.Text, Top);
  if WantsShortcut then Who := 'Oui' else Who := 'Non';
  SummaryRow(icDesktop, 3, 'Raccourci sur le Bureau', Who, Top);
  Cursor_ := Cursor_ + 2 + 19.8;
end;

procedure DetailsBlock();
var
  Button: TNewButton;
  Text: String;
begin
  if ShowDetails then Text := 'Masquer les détails' else Text := 'Voir les détails';
  if not Dry then
  begin
    Button := NewButton(Text);
    Button.OnClick := @ToggleDetails;
    DressControl(Button, pkLink, icClosed + Ord(ShowDetails), Text, '', Left_ + 2, Cursor_, 170, 38, True);
  end;
  Cursor_ := Cursor_ + 44;
  DetailsText := nil;
  if ShowDetails then
  begin
    if not Dry then
    begin
      { Two lines, whatever the name of the file. }
      TextBox('x', Left_ + 2, Cursor_ + 6.4, Wide - 4, 160, False, 496, Soft, Paper, False);
      DetailsText := LastText();
      Pieces[GetArrayLength(Pieces) - 1].Leading := 248;
      Say(DetailsText, WizardForm.FilenameLabel.Caption);
    end;
    Cursor_ := Cursor_ + 62.4;
  end;
  Cursor_ := Cursor_ + 19.8;
end;

{ What the page says between its title and its foot. }
procedure WizardContent(ID: Integer);
begin
  if ID = AccountPage.ID then
  begin
    Heading('Qui va utiliser DYS-fr ?');
    ForMe := Choice(icPerson, 'Seulement moi', 'Recommandé. Pas besoin d’un administrateur.', not AllUsersBefore());
    ForAll := Choice(icGroup, 'Tout le monde', 'Pour tous les comptes, avec l’accord d’un administrateur.', AllUsersBefore());
    Cursor_ := Cursor_ + 4.8;
  end;
  case ID of
    wpSelectDir:
      begin
        Heading('Où installer DYS-fr ?');
        FolderBlock();
      end;
    wpSelectTasks:
      begin
        Heading('Une icône sur le Bureau ?');
        Paragraph('Un raccourci permet d’ouvrir DYS-fr directement depuis le Bureau.');
        Shortcut := Box('Créer un raccourci sur le Bureau', WantsShortcut);
        Note(icInfo, 'Tu retrouveras aussi DYS-fr dans le menu Démarrer.', '', False);
      end;
    wpReady:
      begin
        Heading('Tout est prêt ?');
        SummaryBlock();
      end;
    wpInstalling:
      begin
        Heading('Installation en cours…');
        Paragraph('Tu peux laisser cette fenêtre ouverte.');
        ProgressBlock('Copie des fichiers', WizardForm.ProgressGauge);
        DetailsBlock();
      end;
    wpFinished:
      begin
        Heading('DYS-fr est prêt !');
        Paragraph('Tu peux maintenant écrire et corriger tes textes, même sans Internet.');
        LaunchNow := Box('Ouvrir DYS-fr maintenant', WantsLaunch);
      end;
  end;
end;

{ Something Inno Setup has to tell before copying, such as a program that is in the way: its own page, on ours. }
procedure PreparingContent();
begin
  Title := 'Un moment…';
  TextBox(Title, Left_, 110, Wide, 320, True, 410, Ink, Paper, True);
  with WizardForm do
  begin
    OuterNotebook.SetBounds(Px(Left_), Px(160), Px(Wide), Px(300));
    InnerPage.Color := Bgr(Paper);
    PreparingPage.Color := Bgr(Paper);
    MainPanel.Visible := False;
    Bevel1.Visible := False;
    InnerNotebook.SetBounds(0, 0, Px(Wide), Px(300));
    PreparingLabel.Font := FontOf(160, False, False);
    PreparingLabel.Font.Color := Bgr(Ink);
    PreparingLabel.Width := Px(Wide) - PreparingLabel.Left;
    PreparingMemo.Font := FontOf(150, False, False);
    PreparingMemo.Width := Px(Wide) - PreparingMemo.Left;
    PreparingYesRadio.Font := FontOf(150, False, False);
    PreparingYesRadio.Width := Px(Wide) - PreparingYesRadio.Left;
    PreparingNoRadio.Font := FontOf(150, False, False);
    PreparingNoRadio.Width := Px(Wide) - PreparingNoRadio.Left;
    OuterNotebook.Visible := True;
  end;
end;

function SceneOf(ID: Integer): String;
begin
  Result := 'parcel';
  case ID of
    wpSelectDir: Result := 'folder';
    wpSelectTasks: Result := 'monitor';
    wpReady: Result := 'book';
    wpPreparing, wpInstalling: Result := 'working';
    wpFinished: Result := 'ready';
  end;
end;

{ Counts only the pages that the person sees: an update does not ask for the account nor the folder. }
function StepOf(ID: Integer; var Steps: Integer): Integer;
var
  Account, Folder: Integer;
begin
  Account := 1;
  Folder := 1;
  if ForMeBefore() or (IsAdminInstallMode() and (CallerWindow() = 0)) then Account := 0;
  if WizardForm.PrevAppDir <> '' then Folder := 0;
  Steps := Account + Folder + 2;
  Result := 0;
  if ID = AccountPage.ID then Result := 1;
  case ID of
    wpSelectDir: Result := Account + 1;
    wpSelectTasks: Result := Account + Folder + 1;
    wpReady: Result := Account + Folder + 2;
  end;
end;

{ Draws the page where the wizard is now. }
procedure BuildWizard();
var
  ID, Step, Steps, Symbol: Integer;
  Text: String;
  Right: Double;
begin
  ID := WizardForm.CurPageID;
  Step := StepOf(ID, Steps);
  Freeze(WizardForm);
  try
    with WizardForm do
    begin
      OuterNotebook.Visible := False;
      DirEdit.Visible := False;
      DirBrowseButton.Visible := False;
      ProgressGauge.Visible := ID = wpInstalling;
    end;
    Clear(WizardForm);
    OpenStage(WizardForm, WizardStage);
    DrawCard(SceneOf(ID));
    Dry := False;
    DrawHeader('Installation', Step, Steps);
    DrawFoot();
    if ID = wpPreparing then
      PreparingContent()
    else
    begin
      Dry := True;
      Cursor_ := 0;
      WizardContent(ID);
      Centre(Step, True);
      Dry := False;
      WizardContent(ID);
    end;

    Right := Left_ + Wide;
    if WizardForm.NextButton.Visible then
    begin
      Text := 'Suivant';
      Symbol := icRight;
      if ID = wpReady then begin Text := 'Installer'; Symbol := icEnter; end;
      if ID = wpFinished then begin Text := 'Terminer'; Symbol := icCheck; end;
      Right := FootButton(WizardForm.NextButton, pkPrimary, Symbol, Text, Right, 500, False);
    end;
    if WizardForm.BackButton.Visible then
      FootButton(WizardForm.BackButton, pkSecondary, icLeft, 'Retour', Right, 500, False);
    if WizardForm.CancelButton.Visible then
      if ID = wpInstalling then
        FootButton(WizardForm.CancelButton, pkSecondary, icNone, 'Annuler', Right, 500, False)
      else
        CancelLink(WizardForm.CancelButton, 'Annuler', False);
    CloseStage();
  finally
    Thaw();
  end;
end;

{ --- The events of the wizard ---------------------------------------------------------------- }

procedure ExtractLook();
begin
  ExtractTemporaryFiles('{tmp}\*.png');
  ExtractTemporaryFiles('{tmp}\Lexend-*.ttf');
end;

<event('InitializeWizard')>
procedure InitializeLook();
var
  Area: TBox;
  Continued: Boolean;
begin
  AccountPage := CreateCustomPage(wpWelcome, 'Qui va utiliser DYS-fr ?', '');
  WantsShortcut := True;
  WantsLaunch := True;
  if HasParameter('/VERYSILENT') then
    Exit;
  try
    ExtractLook();
    if not LoadLook() then
      Exit;
    Continued := (CallerWindow() <> 0) and GetWindowRect(CallerWindow(), Area);
    DressWindow(WizardForm, Continued, Area.Left, Area.Top);
    WizardForm.Bevel.Visible := False;
    WizardForm.BeveledLabel.Visible := False;
    WizardForm.FilenameLabel.Width := 10000;               { hidden: it only has to keep the whole path }
    Listen(WizardForm, False);
    InnoNext := WizardForm.NextButton.OnClick;
    WizardForm.NextButton.OnClick := @CheckFolder;
  except
    Dressed := False;
    Log('The windows stay as Inno Setup draws them: ' + GetExceptionMessage);
  end;
end;

<event('ShouldSkipPage')>
function SkipAccount(PageID: Integer): Boolean;
begin
  { Already for everybody, or an update of the DYS-fr of this account: nothing to ask. Without our drawings
    the page would be empty. }
  Result := (PageID = AccountPage.ID) and (not Dressed or IsAdminInstallMode() or ForMeBefore());
end;

<event('CurPageChanged')>
procedure DrawPage(CurPageID: Integer);
begin
  if not Dressed then
    Exit;
  if CallerWindow() <> 0 then
    ShowWindow(CallerWindow(), 0);
  PathError := '';
  { Never a restart that nobody has been told about. }
  if (CurPageID = wpFinished) and WizardForm.YesRadio.Visible then
    WizardForm.NoRadio.Checked := True;
  BuildWizard();
  if CurPageID = AccountPage.ID then
    if ForAll.Checked then WizardForm.ActiveControl := ForAll else WizardForm.ActiveControl := ForMe;
  WizardForm.Caption := Title + ' · {#Product}';
end;

<event('CurInstallProgressChanged')>
procedure ShowProgress(CurProgress, MaxProgress: Integer);
var
  Task: String;
begin
  if not Dressed or (WizardForm.CurPageID <> wpInstalling) then
    Exit;
  Task := WizardForm.StatusLabel.Caption;
  if (Task = SetupMessage(msgStatusExtractFiles)) and (Pos('\engine\', WizardForm.FilenameLabel.Caption) > 0) then
    Task := 'Préparation du correcteur';
  Say(TaskText, Task);
  Say(DetailsText, WizardForm.FilenameLabel.Caption);
end;

{ Continues in another Setup with the rights of an administrator. This one waits, and appears again if Windows
  or the person say no: the other one hides it as soon as it has a window. Exec refuses to start Setup itself. }
procedure ContinueForAll();
var
  Launch: TLaunch;
  Message: TMessage_;
begin
  Launch.Size := 60;
  Launch.Mask := $40;                        { give back the process }
  Launch.Wnd := WizardForm.Handle;
  Launch.Verb := 'runas';
  Launch.Path := ExpandConstant('{srcexe}');
  Launch.Parameters := Format('/ALLUSERS /CONTINUE=%d', [WizardForm.Handle]);
  Launch.Show := SW_SHOWNORMAL;
  if not ShellExecuteEx(Launch) or (Launch.Process = 0) then
    Exit;
  WizardForm.Enabled := False;
  while WaitForSingleObject(Launch.Process, 30) = $102 do
    while PeekMessage(Message, 0, 0, 0, 1) do
    begin
      TranslateMessage(Message);
      DispatchMessage(Message);
    end;
  CloseHandle(Launch.Process);
  WizardForm.Enabled := True;
  if IsWindowVisible(WizardForm.Handle) then
    Exit;
  { Inno Setup closes only a window that is shown: this one, out of the screen. }
  Leaving := True;
  WizardForm.Left := -32000;
  ShowWindow(WizardForm.Handle, 8);
  WizardForm.Close;
end;

{ A whole path, with its drive: C:\… Inno Setup checks the rest. }
function GoodPath(Path: String): Boolean;
var
  I: Integer;
begin
  Result := (Length(Path) > 3) and (Copy(Path, 2, 2) = ':\') and DirExists(Copy(Path, 1, 3)) and (Pos(Uppercase(Copy(Path, 1, 1)), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ') > 0);
  for I := 4 to Length(Path) do
    if Pos(Path[I], '/:*?"<>|') > 0 then
      Result := False;
end;

{ Before Inno Setup looks at the folder: its answer is a box of Windows. }
procedure CheckFolder(Sender: TObject);
begin
  if (WizardForm.CurPageID <> wpSelectDir) or GoodPath(Trim(WizardForm.DirEdit.Text)) then
  begin
    InnoNext(Sender);
    Exit;
  end;
  PathError := 'Choisis un dossier avec « Parcourir » ou écris son chemin complet.';
  BuildWizard();
  WizardForm.ActiveControl := WizardForm.DirEdit;
end;

<event('NextButtonClick')>
function KeepAnswers(CurPageID: Integer): Boolean;
begin
  Result := True;
  if not Dressed or WizardSilent() then
    Exit;
  if (CurPageID = AccountPage.ID) and ForAll.Checked then
  begin
    ContinueForAll();
    Result := False;
  end;
  case CurPageID of
    wpSelectTasks:
      begin
        WantsShortcut := Shortcut.Checked;
        if WantsShortcut then WizardSelectTasks('desktopicon') else WizardSelectTasks('!desktopicon');
      end;
    wpFinished:
      if WizardForm.RunList.Items.Count > 0 then
        WizardForm.RunList.Checked[0] := LaunchNow.Checked;
  end;
end;

<event('CancelButtonClick')>
procedure AskCancel(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  if not Dressed then
    Exit;
  Confirm := False;
  if not Leaving then
    Cancel := Ask(WizardForm, 'Annuler l’installation ?', 'DYS-fr ne sera pas installé.', 'Annuler l’installation', 'Continuer');
end;

<event('DeinitializeSetup')>
procedure ForgetLook();
begin
  if Dressed then
    RemoveWindowSubclass(WizardForm.Handle, Paint, 1);
  UnloadLook();
end;

{ --- The uninstaller ------------------------------------------------------------------------- }

{ Inno Setup asks and says goodbye with boxes of its own, except with /SILENT. So the uninstaller that the person
  opens starts another one with /SILENT and /WINDOWS, and that one shows these windows instead. }

function OwnWindows(): Boolean;
begin
  Result := Dressed and HasParameter('/WINDOWS');
end;

procedure CopyLook();
var
  Found: TFindRec;
begin
  if FindFirst(ExpandConstant('{app}\uninstall\*'), Found) then
  try
    repeat
      if (Found.Attributes and FILE_ATTRIBUTE_DIRECTORY) = 0 then
        CopyFile(ExpandConstant('{app}\uninstall\') + Found.Name, ExpandConstant('{tmp}\') + Found.Name, False);
    until not FindNext(Found);
  finally
    FindClose(Found);
  end;
end;

{ One window after another in the same place, without the animation of Windows: they look like a single one. }
procedure PlaceForm(Form: TSetupForm);
var
  Value: Longint;
begin
  DressWindow(Form, Placed, PlaceLeft, PlaceTop);
  Value := 1;
  SetWindowAttribute(Form.Handle, 3, Value, 4);
end;

procedure RememberPlace(Form: TSetupForm);
begin
  Placed := True;
  PlaceLeft := Form.Left;
  PlaceTop := Form.Top;
end;

procedure RemovalContent(Kind: Integer);
begin
  case Kind of
    1:
      begin
        Heading('Désinstaller DYS-fr ?');
        if IsAdminInstallMode() then
        begin
          Paragraph('DYS-fr et ses raccourcis seront retirés pour tous les utilisateurs de cet ordinateur.');
          Note(icLock, 'Les données personnelles de chaque compte seront conservées.', '', False);
        end
        else
        begin
          Paragraph('DYS-fr et ses raccourcis seront retirés de ton compte.');
          Note(icLock, 'Tu pourras ensuite choisir de garder ' + PersonalData + '.', '', False);
        end;
      end;
    2:
      begin
        Heading('Garder tes données ?');
        Paragraph('Tu peux garder ' + PersonalData + '.');
        KeepChoice := Choice(icLock, 'Garder mes données', 'Je pourrai les réutiliser.', True);
        Choice(icRemove, 'Effacer mes données', 'Cette action est définitive.', False);
        Cursor_ := Cursor_ + 4.8;
      end;
    3:
      begin
        Heading('DYS-fr a été désinstallé.');
        if FileExists(ExpandConstant('{app}\DYS-fr.exe')) then
          Paragraph('Certains fichiers sont restés dans son dossier. Tu peux les supprimer.');
        if IsAdminInstallMode() then
          Note(icCheck, 'Les données de chaque compte ont été conservées.', '', True)
        else if DataKept then
          Note(icCheck, 'Tes données ont été conservées.', '', True)
        else
          Note(icCheck, 'Tes données ont été effacées.', '', True);
      end;
    4:
      begin
        Heading('Désinstallation en cours…');
        Paragraph('Tu peux laisser cette fenêtre ouverte.');
        ProgressBlock('Retrait des fichiers de DYS-fr', UninstallProgressForm.ProgressBar);
      end;
  end;
end;

procedure BuildRemoval(Form: TSetupForm; Kind: Integer; Scene: String; var Canvas_: TBitmapImage);
begin
  PlaceForm(Form);
  OpenStage(Form, Canvas_);
  DrawCard(Scene);
  Dry := False;
  DrawHeader('Désinstallation', 0, 0);
  if Kind <> 4 then
    DrawFoot();
  Dry := True;
  Cursor_ := 0;
  RemovalContent(Kind);
  Centre(0, Kind <> 4);
  Dry := False;
  RemovalContent(Kind);
  Form.Caption := Title + ' · {#Product}';
  Listen(Form, False);
end;

procedure Accept(Sender: TObject);
begin
  Accepted := True;
end;

{ Before a window goes: the program may be open (1), and erasing is asked twice (2). Closing it keeps everything. }
procedure MayLeave(Sender: TObject; var CanClose: Boolean);
var
  Form: TSetupForm;
begin
  Form := TSetupForm(Sender);
  if not Accepted then
    Exit;
  if LeavingKind = 1 then
    while CanClose and CheckForMutexes('{#MutexName}') do
      CanClose := Ask(Form, 'DYS-fr est ouvert.', 'Ferme DYS-fr, puis réessaie.', 'Réessayer', 'Revenir');
  if (LeavingKind = 2) and not KeepChoice.Checked then
    CanClose := Ask(Form, 'Effacer tes données ?', 'Tu perdras ' + PersonalData + '.', 'Tout effacer', 'Revenir au choix');
  if not CanClose then
    Accepted := False;
end;

{ The windows with buttons: 1 confirm, 2 the data, 3 goodbye. True: remove (1), keep the data (2). }
function RemovalWindow(Kind: Integer; Scene: String): Boolean;
var
  Form: TSetupForm;
  Canvas_: TBitmapImage;
  First, Second: TNewButton;
  Right: Double;
begin
  Form := CreateCustomForm(Px(WindowWidth), Px(WindowHeight), False, False);
  Canvas_ := nil;
  try
    BuildRemoval(Form, Kind, Scene, Canvas_);
    Right := Left_ + Wide;
    First := NewButton('');
    First.Default := True;
    First.ModalResult := mrOk;
    case Kind of
      1:
        begin
          Second := NewButton('');
          Second.ModalResult := mrOk;
          Second.OnClick := @Accept;
          Right := FootButton(Second, pkSecondary, icRemove, 'Désinstaller', Right, 500, True);
          First.ModalResult := mrCancel;
          FootButton(First, pkPrimary, icNone, 'Annuler', Right, 500, True);
        end;
      2:
        begin
          First.OnClick := @Accept;
          FootButton(First, pkPrimary, icCheck, 'Confirmer', Right, 500, True);
        end;
      3: FootButton(First, pkPrimary, icCheck, 'Fermer', Right, 500, True);
    end;
    First.Cancel := Kind <> 2;
    if Kind = 2 then Form.ActiveControl := KeepChoice else Form.ActiveControl := First;
    CloseStage();
    LeavingKind := Kind;
    Accepted := False;
    Form.OnCloseQuery := @MayLeave;
    Result := Form.ShowModal = mrOk;
    if Kind = 2 then
      Result := not Result or KeepChoice.Checked;
    RememberPlace(Form);
  finally
    Clear(Form);
    RemoveWindowSubclass(Form.Handle, Paint, 1);
    Form.Free;
  end;
end;

<event('InitializeUninstall')>
function ConfirmRemoval(): Boolean;
var
  Code: Integer;
  Options: String;
begin
  Result := True;
  if HasParameter('/WINDOWS') then
  begin
    CopyLook();
    if LoadLook() then
      Result := RemovalWindow(1, 'suitcase')
    else
      Result := MsgBox('Désinstaller DYS-fr ?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
  end
  else if not UninstallSilent() and FileExists(ExpandConstant('{app}\uninstall\city.png')) then
  begin
    AllowSetForegroundWindow(-1);
    Options := '/SILENT /WINDOWS';
    if HasParameter('/KEEPDATA') then Options := Options + ' /KEEPDATA';
    if HasParameter('/PURGEDATA') then Options := Options + ' /PURGEDATA';
    Result := not Exec(ExpandConstant('{uninstallexe}'), Options, '', SW_SHOWNORMAL, ewNoWait, Code);
  end;
end;

<event('InitializeUninstallProgressForm')>
procedure DressRemoval();
var
  Canvas_: TBitmapImage;
begin
  if not OwnWindows() then
    Exit;
  UninstallProgressForm.OuterNotebook.Visible := False;
  UninstallProgressForm.Bevel.Visible := False;
  UninstallProgressForm.BeveledLabel.Visible := False;
  UninstallProgressForm.CancelButton.Visible := False;
  Canvas_ := nil;
  BuildRemoval(UninstallProgressForm, 4, 'working', Canvas_);
  CloseStage();
end;

{ False: the person wants to erase the data. }
function KeepsData(): Boolean;
begin
  DataKept := HasParameter('/KEEPDATA') or RemovalWindow(2, 'book');
  Result := DataKept;
end;

<event('CurUninstallStepChanged')>
procedure SayGoodbye(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usDone) and OwnWindows() then
    RemovalWindow(3, 'bye');
end;

<event('DeinitializeUninstall')>
procedure ForgetRemoval();
begin
  UnloadLook();
end;
