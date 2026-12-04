; Instalador do Clipa Isso! (Inno Setup 6)
; Gerado automaticamente pelo GitHub Actions a partir da pasta "dist".

#define AppName "Clipa Isso"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8E4C2C51-6A2B-4F0E-9B53-3C1D5A7E2F10}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=FabetaGames
AppPublisherURL=https://github.com/FabetaGames/Clipe-no-OBS-comando-de-voz
DefaultDirName={sd}\ClipaIsso
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\Output
OutputBaseFilename=ClipaIsso-Setup-{#AppVersion}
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
Name: "{group}\Pasta do Clipa Isso"; Filename: "{app}"
Name: "{group}\Leia-me"; Filename: "{app}\LEIA-ME.md"
Name: "{group}\Desinstalar Clipa Isso"; Filename: "{uninstallexe}"

[UninstallRun]
Filename: "{app}\python\python.exe"; Parameters: """{app}\configurar_obs.py"" --remover"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "RemoverScriptOBS"

[UninstallDelete]
Type: files; Name: "{app}\opcoes.json"
Type: files; Name: "{app}\microfones.txt"
Type: files; Name: "{app}\.ativo"
Type: files; Name: "{app}\*.log"
Type: filesandordirs; Name: "{app}\__pycache__"

[Code]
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

// O script do OBS não lê pastas com acentos
function NextButtonClick(CurPageID: Integer): Boolean;
var
  I: Integer;
  Pasta: String;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    Pasta := WizardDirValue;
    for I := 1 to Length(Pasta) do
      if Ord(Pasta[I]) > 127 then
      begin
        MsgBox('Escolha uma pasta sem acentos ou caracteres especiais (ex.: C:\ClipaIsso).',
               mbError, MB_OK);
        Result := False;
        Exit;
      end;
  end;
end;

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
  App, Py: String;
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
  if ExecAsOriginalUser(Py, '"' + App + '\configurar_obs.py" --instalar', App,
                        SW_HIDE, ewWaitUntilTerminated, Codigo) then
  begin
    if Codigo = 3 then
      MsgBox('Não encontrei as configurações do OBS Studio neste usuário.' + #13#10 + #13#10 +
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
