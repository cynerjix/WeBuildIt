"""The code that goes INTO Studio, run with the real Luau runtime in a pretend Roblox (tests_fake/roblox_env.luau): the UI kit,
both audits and every rule. Skipped when `luau` isn't installed. Physics and looks still need real Studio."""
import json
import unittest

import app
import quality
from tests_fake import roblox_sim as sim

PLACE = """
local function part(name, x, y, z, sx, sy, sz, parent)
	local p = Instance.new("Part") p.Name = name p.Anchored = true p.Size = Vector3.new(sx, sy, sz) p.CFrame = CFrame.new(x, y, z) p.Parent = parent or workspace
	return p
end
local function model(name) local m = Instance.new("Model") m.Name = name m.Parent = workspace return m end
part("Ground", 0, -1, 0, 500, 2, 500)
"""


@unittest.skipUnless(sim.HAVE, "Install the Luau CLI to run the Studio scripts")
class StudioSimTests(unittest.TestCase):
    def audit(self, code, play=False, style=None):
        r = quality.parse(sim.run(PLACE + code + "\n" + quality.script(style, play)))
        self.assertIsNotNone(r)
        return {(f["rule"], f["path"]) for f in r["errors"]}, {(f["rule"], f["path"]) for f in r["warnings"]}

    def test_clean_place_has_no_findings(self):
        errs, warns = self.audit("""
local house = model("House")
part("Wall", 0, 6, 0, 20, 12, 1, house) part("Roof", 0, 12.5, 0, 20, 1, 20, house)
local chair = model("WoodChair") part("SeatPart", 3, 1.5, 6, 2, 3, 2, chair) part("Back", 3, 3.5, 7, 2, 1, 0.5, chair)
local cloud = model("Cloud") part("Puff", 0, 120, 0, 20, 5, 20, cloud)
""")
        self.assertEqual((errs, warns), (set(), set()))

    def test_world_rules(self):
        errs, warns = self.audit("""
part("Loose", 50, 5, 0, 2, 2, 2).Anchored = false
part("Twin", 60, 5, 0, 2, 2, 2) part("Twin2", 60, 5, 0, 2, 2, 2)
local door = model("ShopDoor") part("A", 0, 1, 40, 2, 2, 1, door) part("B", 1, 1, 40, 2, 2, 1, door)
local crate = model("Barrel") part("Body", 80, 5, 0, 3, 4, 3, crate)
local lamp = model("Lamp") part("Pole", 100, 5, 0, 1, 10, 1, lamp) part("Bulb", 104, 9, 0, 1, 1, 1, lamp)
local r1 = model("RockA") part("P", 130, 2, 0, 6, 4, 6, r1) local r2 = model("RockB") part("P", 131, 2, 0, 6, 4, 6, r2)
local L = game:GetService("Lighting") L.ClockTime = 0 L.Ambient = Color3.new(0, 0, 0) L.OutdoorAmbient = Color3.new(0, 0, 0) L.FogEnd = 40
""")
        self.assertIn(("loose_part", "Workspace.Loose"), errs)
        self.assertIn(("duplicate_part", "Workspace.Twin2"), errs)
        for want in (("odd_size", "Workspace.ShopDoor"), ("floating_model", "Workspace.Barrel"), ("detached_piece", "Workspace.Lamp.Bulb"),
                     ("models_overlap", "Workspace.RockA"), ("too_dark", "Lighting"), ("thick_fog", "Lighting")):
            self.assertIn(want, warns)

    def test_new_3d_rules_only_advise(self):
        self.assertFalse({"odd_size", "floating_model", "detached_piece", "models_overlap", "heavy_model", "too_dark"} & quality.BLOCKING)

    def test_script_rules(self):
        errs, warns = self.audit("""
local function script_(name, src) local s = Instance.new("Script") s.Name = name s.Source = src s.Parent = game:GetService("ServerScriptService") end
script_("Bad", "Remote.OnServerEvent:Connect(function(p, n) p.Coins += n end)\\nwhile true do x() end\\nrequire(123456789)\\nstore:SetAsync(1, 2)")
script_("Good", "-- while true do\\nRemote.OnServerEvent:Connect(function(p, n) if type(n) ~= 'number' then return end end)\\npcall(function() store:SetAsync(1, 2) end)")
""")
        self.assertEqual({r for r, p in errs}, {"remote_no_validation", "busy_loop", "backdoor", "datastore_no_pcall"})
        self.assertEqual({p for r, p in errs}, {"ServerScriptService.Bad"})

    def test_play_mode_audit_sees_script_built_ui(self):
        errs, _ = self.audit("""
local pl = Instance.new("Player") pl.Parent = game:GetService("Players")
game:GetService("Players").LocalPlayer = pl
local pg = Instance.new("PlayerGui", pl) local g = Instance.new("ScreenGui", pg) g.Name = "Shop"
local b = Instance.new("TextButton", g) b.Name = "Buy" b.Size = UDim2.fromOffset(200, 60) b.Position = UDim2.fromOffset(600, 100)
local list = Instance.new("ScrollingFrame", g) list.Name = "List" list.Size = UDim2.fromOffset(300, 200) list.CanvasSize = UDim2.fromOffset(300, 400)
local ok = Instance.new("Frame", list) ok.Name = "Ok" ok.Size = UDim2.fromOffset(100, 100) ok.Position = UDim2.fromOffset(0, 250)
local lost = Instance.new("Frame", list) lost.Name = "Lost" lost.Size = UDim2.fromOffset(100, 100) lost.Position = UDim2.fromOffset(0, 500)
""".replace('game:GetService("Players").LocalPlayer = pl', 'SIM.set(game:GetService("Players"), "LocalPlayer", pl)'), play=True)
        self.assertEqual({(r, p.split(".")[-1]) for r, p in errs}, {("offscreen_on_phone", "Buy"), ("outside_scroll_canvas", "Lost")})

    def test_ui_kit_runs_and_fits_a_phone(self):
        for folder in ("workspace", "game-template"):
            out = sim.run("""
local kit = game:GetService("ReplicatedStorage").Client.ui.kit
local gui = Instance.new("ScreenGui", game:GetService("StarterGui"))
local Panel, ShopCard, Toast, TabBar, Counter = require(kit.Panel), require(kit.ShopCard), require(kit.Toast), require(kit.TabBar), require(kit.CurrencyCounter)
local bought, picked = 0, ""
local f, content = Panel.new({ title = "Shop", parent = gui })
local grid = ShopCard.grid(content)
SIM.set(grid, "AbsoluteSize", Vector2.new(343, 166))
local card = ShopCard.new({ name = "Boots", price = 1500, onBuy = function() bought += 1 end, parent = grid })
SIM.click(card.Buy)
local bar = TabBar.new({ tabs = { "Items", "Pets" }, onSelect = function(n) picked = n end, parent = content })
SIM.click(bar.Frame.Tab_Pets)
local c = Counter.new({ value = 10, parent = gui }) c:Set(1234567)
Toast.show(gui, "one") Toast.show(gui, "two", "good")
local toasts = 0 for _, x in gui:GetChildren() do if x.Name == "Toast" then toasts += 1 end end
local cell = grid:FindFirstChildOfClass("UIGridLayout").CellSize
Panel.open(f) SIM.click(f.Button)
print("KIT", bought, picked, c.Frame.Amount.Text, f.Visible, card.Buy.Label.Text, toasts, cell.X.Offset, cell.Y.Offset)
f.Visible = true
""" + quality.script(), sim.kit(app.ROOT / folder))
            self.assertIn("KIT\t1\tPets\t1.2M\tfalse\t1.5K\t1\t102\t127", out)   # cards have a real height
            r = quality.parse(out)
            self.assertEqual([f for f in r["errors"]], [])
            self.assertEqual([f for f in r["warnings"]], [])   # every button is big enough to tap

    def test_testers_audit_runs(self):
        for folder in ("workspace", "game-template"):
            r = json.loads(sim.run(PLACE + (app.ROOT / folder / "tools/quality_audit.luau").read_text()).split("VILLAGE_AUDIT ", 1)[1].splitlines()[0])
            self.assertEqual((r["counts"]["parts"], r["verdict"]), (1, "PASS"))   # Terrain isn't a part

    def test_pretend_roblox_catches_typos(self):
        for bad in ('Instance.new("Frame").Sizee = 1', 'Instance.new("Frame").Size = 5', "print(Enum.Font.Fredokaa)", 'game:GetService("Playerz")'):
            with self.assertRaises(AssertionError, msg=bad):
                sim.run(bad)


if __name__ == "__main__":
    unittest.main()
