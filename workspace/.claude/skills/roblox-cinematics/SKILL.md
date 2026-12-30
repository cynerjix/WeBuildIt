---
name: roblox-cinematics
description: Use for cutscenes, intro sequences, camera paths, and trailer/thumbnail shots in Roblox.
---
# Cinematics

## Cutscene pattern (client-side)
- Put camera points as invisible anchored Parts in `Workspace/Cinematics/<SceneName>/Shot1, Shot2...`
  (CanCollide/CanQuery off, Transparency 1). Each part's CFrame = camera position + look direction.
- `src/client/controllers/CutsceneController.luau`:
  ```lua
  local TweenService = game:GetService("TweenService")
  local cam = workspace.CurrentCamera
  local function play(sceneName, durations)
  	local shots = workspace.Cinematics[sceneName]
  	cam.CameraType = Enum.CameraType.Scriptable
  	cam.CFrame = shots.Shot1.CFrame
  	for i = 2, #shots:GetChildren() do
  		local t = TweenService:Create(cam, TweenInfo.new(durations[i] or 3, Enum.EasingStyle.Sine), { CFrame = shots["Shot"..i].CFrame })
  		t:Play(); t.Completed:Wait()
  	end
  	cam.CameraType = Enum.CameraType.Custom
  end
  ```
- Add letterbox bars (two black Frames tweening in), hide the HUD during the scene, a Skip button,
  and only auto-play the intro once (store `SeenIntro` in player data).
- Freeze player movement during scenes (set the character's controls off client-side), restore after.

## Good shots
- Establishing wide shot → slow push-in on the key thing → hero shot of the player.
- 2-4 seconds per shot. Ease Sine/Quad. Use FieldOfView 50-60 for drama.
- Lighting: ColorCorrection + Bloom + DepthOfField during scenes only.

## Trailer / thumbnail shots
Set up the shot, hide UI, screenshot through the MCP, save the angle as a Part under
`Workspace/Cinematics/Thumbnails` so it can be reshot later.
