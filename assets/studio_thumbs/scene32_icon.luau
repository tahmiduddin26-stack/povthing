-- Square icon: the hero on one pillar, the floor made of the game's real monsters. Same needs as scene30_boss.luau.
-- Capture and crop the middle square.
local RS=game:GetService("ReplicatedStorage")
local Code=RS.Shared.ThumbTmpCode
local K=require(Code.Kit:Clone()) local V,A,C=Vector3.new,K.A,Color3.fromRGB
local r=Random.new(12) local BK=C(0,0,0)
local Rigs=require(RS.Shared.Rigs) local GroundColors=require(RS.Shared.GroundColors)
local Gear=require(game.StarterPlayer.StarterPlayerScripts.Client.Game.ArenaGear)
local S=K.scene(3) S.cf=CFrame.new(12000,500,-6000)
local e,t=V(0,82,50),V(0,13,0)
local fov=34 local cam=CFrame.lookAt(e,t) local th=math.tan(math.rad(fov/2))
local function at(u,v,d) return cam:PointToWorldSpace(V(u*d*th,v*d*th,-d)) end -- u, v: -1..1 of the square
K.part(S,V(400,1,400),CFrame.new(0,-2,0),C(60,40,90))
-- the floor: two dozen different monsters, never the same two side by side
local kinds={"Gloopling","Pumpkrawl","Krabkrush","Crystalisk","CinderImp","Cactoid","Pufferpop","Spookle","Thornback","DuneDog",
 "Jellyzap","Blorbit","Sprout","Grimgrave","Scorchpup","Anglerfright","Scarab","Batbrat","Saucerling","Buzzer",
 "ObsidianKnight","Squidoid","Snagroot","Bonelet"}
local n=0
local row=0
for gz=-66,44,8.2 do row+=1
 local col=0
 for gx=-48,48,9 do col+=1
  local p=V(gx+(row%2)*4.5+r:NextNumber(-1,1),r:NextNumber(-1.5,1),gz+r:NextNumber(-1,1))
  if not (math.abs(p.X)<9 and math.abs(p.Z)<9) then
   local name=kinds[(row*7+col*5)%#kinds+1]
   K.monster(S,name,p,V(p.X*0.4,0,80),r:NextNumber(10.5,12.5),{Head=A(-30),Jaw=A(-26),ArmL=A(r:NextNumber(90,160)),ArmR=A(r:NextNumber(90,160))},{rot=A(30,0,r:NextNumber(-12,12))})
   n+=1 if n%20==0 then task.wait() end end end end
-- the pillar
local world local idx
for i,w in require(RS.Shared.Worlds).list do if w.id=="Molten" then idx,world=i,w end end
local tint=GroundColors.tint(Gear.colors(world,idx).deck,3)
local top=17
local function put(model,y) for name in Rigs.models[model].pieces do Gear.piece(model,name,S.cf*CFrame.new(0,y,0),V(1.45,1,1.45),tint,S.f) end end
put("MoltenCap",top-3)
local y=top-11 while y>-8 do put("MoltenColumn",y) y-=8 end
K.boy(S,V(0,top,0),0,{Waist=A(-4),Neck=A(36),RightShoulder=A(30,0,62),RightElbow=A(0,0,18),LeftShoulder=A(30,0,-62),LeftElbow=A(0,0,-18),
 LeftHip=A(34,0,-20),LeftKnee=A(-52),RightHip=A(34,0,20),RightKnee=A(-52)},"shock",{scale=3.5})
-- three big ones coming for him
K.monster(S,"MagmaGolem",at(-0.55,-0.86,60),V(-6,0,60),15,{Head=A(-28),Jaw=A(-26),ArmL=A(70),ArmR=A(150)},{rot=A(40),line=BK})
K.monster(S,"Krabkrush",at(0.54,-0.82,60),V(6,0,60),13,{Head=A(-28),Jaw=A(-26),ArmL=A(150),ArmR=A(80)},{rot=A(40),line=BK})
K.monster(S,"Grimgrave",V(2,0,13),V(0,0,-30),14,{Head=A(-30),Jaw=A(-26),ArmL=A(165),ArmR=A(150)},{rot=A(14),line=BK})
task.wait(0.5) K.sweep()
workspace.CurrentCamera.FieldOfView=fov
return K.cam(S,e,t).." n="..n
