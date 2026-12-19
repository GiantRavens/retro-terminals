-- :Retro, and the automatic switch. Part of retro-terminals.
--
-- :Retro flips between `retro-ansi` (16-color mode, follows the terminal's
-- ANSI palette) and whatever truecolor scheme you were using. It SAVES your
-- current colorscheme + termguicolors on the way in and RESTORES them on the
-- way out, so it's daily-driver-agnostic -- no scheme name is hardcoded.
--
-- AUTOMATIC: when nvim starts in a window that is wearing a retro machine, it
-- switches to retro-ansi by itself. Two ways to know the machine, in order:
--
--   1. $RETRO_MACHINE, which every profile exports (iTerm2 through
--      tools/retro-boot, Ghostty through its config). Inside tmux it arrives
--      through `update-environment` in integration/tmux-retro-status.conf.
--   2. Failing that, ask the window for its background colour (OSC 11) and
--      look it up in the machines' backgrounds in retro-palettes.zsh. This
--      catches a window repainted with `retro <machine>`. Pure black and pure
--      white are left out of this lookup: several machines use them (Linux
--      console, BBC, Matrix, LCARS, ZX Spectrum), and so do ordinary
--      terminals, so a colour match there would say nothing.
--
-- Any other window keeps your own colorscheme. :Retro
-- still toggles back. Turn the automatic switch off with RETRO_NVIM_AUTO=0 in
-- the environment, or vim.g.retro_auto = false before this file loads.
--
-- Auto-loaded when this repo's integration/nvim dir is on the runtimepath
-- (via a lazy.nvim `dir` spec, or `vim.opt.rtp:append` + sourcing this file).

if vim.g.loaded_retro_ansi then return end
vim.g.loaded_retro_ansi = true

local saved = nil

local function enter()
  saved = { scheme = vim.g.colors_name, tgc = vim.o.termguicolors }
  vim.cmd.colorscheme("retro-ansi")   -- the scheme sets notermguicolors itself
end

local function leave()
  vim.o.termguicolors = (saved == nil) or saved.tgc
  if saved and saved.scheme then
    pcall(vim.cmd.colorscheme, saved.scheme)
  end
  saved = nil
end

vim.api.nvim_create_user_command("Retro", function()
  if vim.g.colors_name == "retro-ansi" then leave() else enter() end
end, { desc = "toggle retro-ansi (nvim follows the terminal ANSI palette)" })

-- ---------------------------------------------------------------- automatic

-- {"2A1E14" = "taliesin", ...} from retro-palettes.zsh at the repo root.
local function machine_backgrounds()
  local here = debug.getinfo(1, "S").source:sub(2)            -- .../plugin/retro.lua
  local root = vim.fn.fnamemodify(here, ":p:h:h:h:h")          -- repo root
  local out = {}
  local f = io.open(root .. "/retro-palettes.zsh", "r")
  if not f then return out end
  for line in f:lines() do
    for key, hex in line:gmatch("_RETRO_BG%[([%w_-]+)%]=(%x%x%x%x%x%x)") do
      out[hex:upper()] = key
    end
  end
  f:close()
  return out
end

-- "\27]11;rgb:2a2a/1e1e/1414\27\\" -> {0.165, 0.118, 0.078}. Terminals answer
-- with 1 to 4 hex digits per channel, each a fraction of its maximum.
local function reply_rgb(seq)
  local r, g, b = seq:match("%]11;rgb:(%x+)/(%x+)/(%x+)")
  if not r then return nil end
  local function frac(h) return tonumber(h, 16) / (16 ^ #h - 1) end
  return { frac(r), frac(g), frac(b) }
end

-- The machine whose background is nearest the reply, if it is near enough.
-- Not an exact match: iTerm2 converts profile colours through a colour space
-- and answers ET 66's #28292B as rgb:2856/2920/2af9 (#28292A); Ghostty answers
-- exactly. Every channel within 5/255 is the same colour to the eye and far
-- closer than any two machines' backgrounds.
local function nearest_machine(rgb, bgs)
  local best, best_d = nil, 5.5 / 255
  for hex, key in pairs(bgs) do
    local d = 0
    for i = 1, 3 do
      local v = tonumber(hex:sub(2 * i - 1, 2 * i), 16) / 255
      d = math.max(d, math.abs(v - rgb[i]))
    end
    if d <= best_d then best, best_d = key, d end
  end
  return best
end

local auto = vim.g.retro_auto ~= false and vim.env.RETRO_NVIM_AUTO ~= "0"
if auto then
  local bgs = machine_backgrounds()
  local known = {}
  for _, key in pairs(bgs) do known[key] = true end
  local named = vim.env.RETRO_MACHINE
  if named and known[named] then
    -- 1. the window says which machine it is
    vim.g.retro_machine = named
    vim.api.nvim_create_autocmd("VimEnter", { once = true, callback = function()
      if vim.g.colors_name ~= "retro-ansi" then enter() end
    end })
    bgs = {}
  end
  -- 2. otherwise ask the window; drop backgrounds too plain to identify
  for hex in pairs(bgs) do
    local lo, hi = 255, 0
    for i = 1, 3 do
      local v = tonumber(hex:sub(2 * i - 1, 2 * i), 16)
      lo, hi = math.min(lo, v), math.max(hi, v)
    end
    if hi <= 5 or lo >= 250 then bgs[hex] = nil end
  end
  if next(bgs) then
    local group = vim.api.nvim_create_augroup("retro_auto", { clear = true })
    vim.api.nvim_create_autocmd("TermResponse", {
      group = group,
      callback = function(ev)
        local seq = type(ev.data) == "table" and ev.data.sequence or ev.data
        local rgb = type(seq) == "string" and reply_rgb(seq)
        if not rgb then return end                -- some other reply: keep listening
        local machine = nearest_machine(rgb, bgs)
        vim.g.retro_machine = machine or false    -- false: asked, not a retro window
        if machine and vim.g.colors_name ~= "retro-ansi" then
          vim.schedule(enter)
        end
        return true                               -- answered: stop listening
      end,
    })
    -- nvim asks the same question at startup to set 'background'; asking
    -- again covers the case where that reply arrived before this file loaded.
    vim.api.nvim_create_autocmd("UIEnter", {
      group = group, once = true,
      callback = function()
        if vim.g.retro_machine ~= nil then return end  -- already answered
        if vim.api.nvim_ui_send then
          vim.api.nvim_ui_send("\27]11;?\27\\")
        else
          io.stdout:write("\27]11;?\27\\")
        end
      end,
    })
  end
end
