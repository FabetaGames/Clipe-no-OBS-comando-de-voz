; Instalador do FBT Clipa Isso (Inno Setup 6)
; Gerado automaticamente pelo GitHub Actions a partir da pasta "dist".

#define AppName "FBT Clipa Isso"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8E4C2C51-6A2B-4F0E-9B53-3C1D5A7E2F10}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=FabetaGames
AppPublisherURL=https://github.com/FabetaGames/Clipe-no-OBS-comando-de-voz
DefaultDirName={sd}\FBTClipaIsso
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\Output
OutputBaseFilename=FBTClipaIsso-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
UninstallDisplayName={#AppName}

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Dirs]
; O programa grava opções e log na própria pasta
Name: "{app}"; Permissions: users-modify

[Files]
Source: "..\dist\*"; DestDir: "{app}"; Excludes: "config.json"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\dist\config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist

[Icons]
Name: "{group}\Testar comando de voz"; Filename: "{app}\python\python.exe"; Parameters: """{app}\clipa_isso.py"" --teste"; WorkingDir: "{app}"
Name: "{group}\Pasta do FBT Clipa Isso"; Filename: "{app}"
Name: "{group}\Leia-me"; Filename: "{app}\LEIA-ME.md"
Name: "{group}\Desinstalar FBT Clipa Isso"; Filename: "{uninstallexe}"

[UninstallRun]
; Tira o script do mesmo OBS que foi configurado (lembrado em obs_dir.txt)
Filename: "{app}\python\python.exe"; Parameters: """{app}\configurar_obs.py"" --remover"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "RemoverScriptOBS"

[UninstallDelete]
Type: files; Name: "{app}\opcoes.json"
Type: files; Name: "{app}\microfones.txt"
Type: files; Name: "{app}\obs_dir.txt"
Type: files; Name: "{app}\.ativo"
Type: files; Name: "{app}\*.log"
Type: filesandordirs; Name: "{app}\__pycache__"

[Code]
var
  PaginaTipo: TInputOptionWizardPage;
  PaginaPasta: TInputDirWizardPage;

// ------------------------------------------------------------------------
// OBS aberto?
// ------------------------------------------------------------------------
function ObsAberto(): Boolean;
var
  Codigo: Integer;
begin
  Result := Exec(ExpandConstant('{cmd}'),
    '/C tasklist /FI "IMAGENAME eq obs64.exe" | find /I "obs64.exe"',
    '', SW_HIDE, ewWaitUntilTerminated, Codigo) and (Codigo = 0);
end;

function EsperarObsFechar(): Boolean;
begin
  Result := True;
  while ObsAberto() do
    if MsgBox('O OBS Studio está aberto.' + #13#10 + #13#10 +
              'Feche o OBS e clique em OK para continuar.',
              mbInformation, MB_OKCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
end;

function InitializeSetup(): Boolean;
begin
  Result := EsperarObsFechar();
end;

function InitializeUninstall(): Boolean;
begin
  Result := EsperarObsFechar();
end;

// ------------------------------------------------------------------------
// OBS portátil
// ------------------------------------------------------------------------
function UsaPortatil(): Boolean;
begin
  Result := PaginaTipo.SelectedValueIndex = 1;
end;

function PastaPortatil(): String;
begin
  Result := RemoveBackslashUnlessRoot(Trim(PaginaPasta.Values[0]));
end;

function TemObs(Pasta: String): Boolean;
begin
  Result := FileExists(AddBackslash(Pasta) + 'bin\64bit\obs64.exe');
end;

function AcharPortatil(): String;
var
  Candidatos: array of String;
  I: Integer;
begin
  Result := '';
  SetArrayLength(Candidatos, 12);
  Candidatos[0] := 'C:\OBS';
  Candidatos[1] := 'C:\OBS Studio';
  Candidatos[2] := 'C:\OBS-Studio';
  Candidatos[3] := 'C:\obs-studio-portable';
  Candidatos[4] := 'C:\OBS Portable';
  Candidatos[5] := 'D:\OBS';
  Candidatos[6] := 'D:\OBS Studio';
  Candidatos[7] := 'D:\OBS-Studio';
  Candidatos[8] := 'D:\OBS Portable';
  Candidatos[9] := ExpandConstant('{userdesktop}\OBS');
  Candidatos[10] := ExpandConstant('{userdesktop}\OBS Studio');
  Candidatos[11] := ExpandConstant('{userdocs}\OBS');
  for I := 0 to GetArrayLength(Candidatos) - 1 do
    if TemObs(Candidatos[I]) then
    begin
      Result := Candidatos[I];
      Exit;
    end;
end;

procedure InitializeWizard();
var
  Portatil, TipoAnterior: String;
begin
  PaginaTipo := CreateInputOptionPage(wpSelectDir,
    'Qual OBS você usa?',
    'Escolha qual OBS Studio o FBT Clipa Isso deve configurar.',
    'O OBS portátil é aquele que roda de uma pasta, sem ser instalado no Windows.',
    True, False);
  PaginaTipo.Add('OBS Studio instalado normalmente');
  PaginaTipo.Add('OBS Studio portátil');

  PaginaPasta := CreateInputDirPage(PaginaTipo.ID,
    'Pasta do OBS portátil',
    'Onde está o seu OBS portátil?',
    'Escolha a pasta principal do OBS portátil, a que contém as pastas "bin" e "config".',
    False, '');
  PaginaPasta.Add('');

  // Reaproveita a escolha de uma instalação anterior; senão tenta achar sozinho
  Portatil := GetPreviousData('PastaOBSPortatil', '');
  if Portatil = '' then
    Portatil := AcharPortatil();
  PaginaPasta.Values[0] := Portatil;

  TipoAnterior := GetPreviousData('TipoOBS', '');
  if TipoAnterior = 'portatil' then
    PaginaTipo.SelectedValueIndex := 1
  else if (TipoAnterior = '') and (Portatil <> '') and
          not DirExists(ExpandConstant('{userappdata}\obs-studio\basic')) then
    PaginaTipo.SelectedValueIndex := 1
  else
    PaginaTipo.SelectedValueIndex := 0;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = PaginaPasta.ID) and not UsaPortatil();
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  if UsaPortatil() then
    SetPreviousData(PreviousDataKey, 'TipoOBS', 'portatil')
  else
    SetPreviousData(PreviousDataKey, 'TipoOBS', 'instalado');
  SetPreviousData(PreviousDataKey, 'PastaOBSPortatil', PastaPortatil());
end;

// ------------------------------------------------------------------------
// Validações ao clicar em "Avançar"
// ------------------------------------------------------------------------
function NextButtonClick(CurPageID: Integer): Boolean;
var
  I: Integer;
  Pasta: String;
begin
  Result := True;

  // O script do OBS não lê pastas com acentos
  if CurPageID = wpSelectDir then
  begin
    Pasta := WizardDirValue;
    for I := 1 to Length(Pasta) do
      if Ord(Pasta[I]) > 127 then
      begin
        MsgBox('Escolha uma pasta sem acentos ou caracteres especiais (ex.: C:\FBTClipaIsso).',
               mbError, MB_OK);
        Result := False;
        Exit;
      end;
  end;

  if CurPageID = PaginaPasta.ID then
  begin
    Pasta := PastaPortatil();
    if not TemObs(Pasta) then
    begin
      MsgBox('Não encontrei o OBS nessa pasta (falta bin\64bit\obs64.exe).' + #13#10 +
             'Escolha a pasta principal do OBS portátil.', mbError, MB_OK);
      Result := False;
    end
    else if not DirExists(AddBackslash(Pasta) + 'config\obs-studio\basic') then
    begin
      MsgBox('Esse OBS portátil ainda não foi aberto nenhuma vez.' + #13#10 + #13#10 +
             'Abra o OBS, feche-o e clique em Avançar de novo.', mbInformation, MB_OK);
      Result := False;
    end;
  end;
end;

// ------------------------------------------------------------------------
// Instalação
// ------------------------------------------------------------------------
// Fecha o programa de voz se estiver rodando (atualização)
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Ativo: String;
begin
  Result := '';
  Ativo := ExpandConstant('{app}\.ativo');
  if FileExists(Ativo) then
  begin
    DeleteFile(Ativo);
    Sleep(2500);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  App, Py, Parametros: String;
  Codigo: Integer;
begin
  if CurStep <> ssPostInstall then
    Exit;
  App := ExpandConstant('{app}');
  Py := App + '\python\python.exe';
  WizardForm.StatusLabel.Caption := 'Configurando o OBS Studio...';

  // Lista os microfones para o painel do OBS
  ExecAsOriginalUser(Py, '"' + App + '\clipa_isso.py" --microfones', App,
                     SW_HIDE, ewWaitUntilTerminated, Codigo);

  // Registra o script no OBS e liga WebSocket + Replay Buffer
  Parametros := '"' + App + '\configurar_obs.py" --instalar';
  if UsaPortatil() then
    Parametros := Parametros + ' --obs-dir "' + PastaPortatil() + '"';

  if ExecAsOriginalUser(Py, Parametros, App, SW_HIDE, ewWaitUntilTerminated, Codigo) then
  begin
    if Codigo = 3 then
      MsgBox('Não encontrei as configurações do OBS Studio.' + #13#10 + #13#10 +
             'Abra o OBS uma vez, feche-o e rode este instalador de novo.',
             mbInformation, MB_OK)
    else if Codigo <> 0 then
      MsgBox('Não consegui configurar o OBS automaticamente.' + #13#10 +
             'Veja o arquivo configurar_obs.log em ' + App + '.',
             mbError, MB_OK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    DeleteFile(ExpandConstant('{app}\.ativo'));
    Sleep(2000);
  end;
end;
