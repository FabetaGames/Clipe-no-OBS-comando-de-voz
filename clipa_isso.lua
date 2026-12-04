--[[
  FBT Clipa Isso - painel do comando de voz dentro do OBS.
  Adicione em: Ferramentas -> Scripts -> "+" -> clipa_isso.lua
  Ele abre o programa de voz junto com o OBS (sem janela) e fecha quando o OBS fecha.
]]

obs = obslua
local ffi = require("ffi")

ffi.cdef[[
void* ShellExecuteA(void* hwnd, const char* op, const char* file,
                    const char* params, const char* dir, int show);
]]
local ok_shell, shell32 = pcall(ffi.load, "shell32")

local FRASES_PADRAO = "salva isso, salve isso, salva o replay, salve o replay"
local iniciado = false

-- Pasta do script, no formato do Windows (C:\...\)
local function pasta()
	return (script_path():gsub("/", "\\"))
end

local function existe(caminho)
	local f = io.open(caminho, "r")
	if f then f:close() return true end
	return false
end

local function aviso(msg)
	obs.script_log(obs.LOG_WARNING, "[FBT Clipa Isso] " .. msg)
end

local function json_texto(s)
	s = s:gsub("\\", "\\\\"):gsub('"', '\\"'):gsub("[\r\n\t]", " ")
	return '"' .. s .. '"'
end

-- Grava as escolhas do painel para o programa de voz ler (ele recarrega sozinho).
local function salvar_opcoes(settings)
	local frases = {}
	for f in string.gmatch(obs.obs_data_get_string(settings, "frases"), "[^,;]+") do
		f = f:gsub("^%s+", ""):gsub("%s+$", "")
		if f ~= "" then table.insert(frases, json_texto(f)) end
	end
	if #frases == 0 then
		for f in string.gmatch(FRASES_PADRAO, "[^,]+") do
			table.insert(frases, json_texto((f:gsub("^%s+", ""))))
		end
	end
	local conteudo = string.format('{"frases": [%s], "microfone": %s, "bip": %s}',
		table.concat(frases, ", "),
		json_texto(obs.obs_data_get_string(settings, "microfone")),
		tostring(obs.obs_data_get_bool(settings, "bip")))

	local f = io.open(pasta() .. "opcoes.json", "w")
	if f then f:write(conteudo) f:close() end
end

local function iniciar()
	if iniciado then return end
	local dir = pasta()
	if dir:find("[\128-\255]") then
		aviso("A pasta tem acentos ou caracteres especiais. Mova-a para algo como C:\\FBTClipaIsso.")
		return
	end
	-- Versão do instalador traz o Python em "python\"; a manual usa ".venv\"
	local pythonw = dir .. "python\\pythonw.exe"
	if not existe(pythonw) then
		pythonw = dir .. ".venv\\Scripts\\pythonw.exe"
	end
	if not existe(pythonw) then
		aviso("Python não encontrado. Reinstale o FBT Clipa Isso (ou rode o iniciar.bat).")
		return
	end
	if not ok_shell then
		aviso("Este script só funciona no Windows.")
		return
	end
	local f = io.open(dir .. ".ativo", "w")
	if f then f:write("1") f:close() end
	shell32.ShellExecuteA(nil, "open", pythonw, '"' .. dir .. 'clipa_isso.py" --obs', dir, 0)
	iniciado = true
	obs.script_log(obs.LOG_INFO, "[FBT Clipa Isso] Comando de voz ligado.")
end

local function parar()
	os.remove(pasta() .. ".ativo")  -- o programa percebe em ~1 s e fecha
	if iniciado then
		obs.script_log(obs.LOG_INFO, "[FBT Clipa Isso] Comando de voz desligado.")
	end
	iniciado = false
end

local function preencher_microfones(lista)
	obs.obs_property_list_clear(lista)
	obs.obs_property_list_add_string(lista, "Padrão do Windows", "")
	local f = io.open(pasta() .. "microfones.txt", "r")
	if f then
		for nome in f:lines() do
			if nome ~= "" then obs.obs_property_list_add_string(lista, nome, nome) end
		end
		f:close()
	end
end

-- ------------------------------------------------------------------------
-- Funções que o OBS chama
-- ------------------------------------------------------------------------
function script_description()
	return [[<h3>FBT Clipa Isso 🎙️</h3>
Diga a frase de comando e o OBS salva o <b>Replay Buffer</b>.<br>
Precisa do Replay Buffer e do servidor WebSocket ligados no OBS.<br>
Log: <i>clipa_isso.log</i> na pasta do script.]]
end

function script_properties()
	local props = obs.obs_properties_create()
	obs.obs_properties_add_bool(props, "ativo", "Ativar comando de voz")
	obs.obs_properties_add_text(props, "frases",
		"Frases de comando\n(separe por vírgula)", obs.OBS_TEXT_DEFAULT)
	local lista = obs.obs_properties_add_list(props, "microfone", "Microfone",
		obs.OBS_COMBO_TYPE_LIST, obs.OBS_COMBO_FORMAT_STRING)
	preencher_microfones(lista)
	obs.obs_properties_add_button(props, "atualizar", "Atualizar lista de microfones",
		function(p, _)
			preencher_microfones(obs.obs_properties_get(p, "microfone"))
			return true
		end)
	obs.obs_properties_add_bool(props, "bip", "Bip ao salvar o clipe")
	return props
end

function script_defaults(settings)
	obs.obs_data_set_default_bool(settings, "ativo", true)
	obs.obs_data_set_default_string(settings, "frases", FRASES_PADRAO)
	obs.obs_data_set_default_string(settings, "microfone", "")
	obs.obs_data_set_default_bool(settings, "bip", true)
end

function script_update(settings)
	salvar_opcoes(settings)
	if obs.obs_data_get_bool(settings, "ativo") then
		iniciar()
	else
		parar()
	end
end

function script_unload()
	parar()
end
