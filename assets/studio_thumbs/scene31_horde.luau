-- Horde fight, seen from high above, on the game's own Gardens map. Same needs as scene30_boss.luau.
local RS=game:GetService("ReplicatedStorage")
local Code=RS.Shared.ThumbTmpCode
local K=require(Code.Kit:Clone()) local V,A,C=Vector3.new,K.A,Color3.fromRGB
local r=Random.new(9) local BK=C(0,0,0)
-- a pillar out of this map's own kit, and no zip lines (they read as stray cables in a picture)
local Gear=require(game.StarterPlayer.StarterPlayerScripts.Client.Game.ArenaGear)
if not Gear.thumbFeature then Gear.thumbFeature=Gear.feature end
Gear.feature=function(f,...) if f.kind~="Zip" then return Gear.thumbFeature(f,...) end end
local Rigs=require(RS.Shared.Rigs) local GroundColors=require(RS.Shared.GroundColors)
local function pillar(S,idx,x,z,top,hx,hz)
 local world=require(RS.Shared.Worlds).list[idx]
 local tint=GroundColors.tint(Gear.colors(world,idx).deck,3)
 local function put(model,y)
  for name in Rigs.models[model].pieces do Gear.piece(model,name,S.cf*CFrame.new(x,y,z),V(hx/5.8,1,hz/5.8),tint,S.f) end end
 put(world.kit.."Cap",top-3)
 local y=top-11 while y>-8 do put(world.kit.."Column",y) y-=8 end end
local AV=require(game.StarterPlayer.StarterPlayerScripts.Client.Game.ArenaView)
require(game.StarterPlayer.StarterPlayerScripts.Client.Game.Anchors).build=function() return {} end
local O=V(9500,500,-6000)
AV.build(1,7,O,1) workspace.Arena.Archivable=false
local S=K.scene(2) S.cf=CFrame.new(O)
local hero=V(-4,17,22)
local e,t=V(10,58,72),V(-1,0,8)
local fov=46 local cam=CFrame.lookAt(e,t) local th=math.tan(math.rad(fov/2)) local asp=16/9
local function at(u,v,d) return cam:PointToWorldSpace(V(u*d*th*asp,v*d*th,-d)) end
K.boy(S,hero,135,{Waist=A(-8,-25,0),Neck=A(0,-70,0),RightShoulder=A(92,0,0),RightElbow=A(8),LeftShoulder=A(80,0,28),LeftElbow=A(20),LeftHip=A(30,0,-14),LeftKnee=A(-30),RightHip=A(-24,0,14),RightKnee=A(-26)},"angry",{scale=2.8})
local boy=S.f:FindFirstChild("Boy")
local hand=S.cf:PointToObjectSpace(boy.RightHand.Position)
local dir=V(0.8,-0.12,-0.6).Unit
local muzzle=K.gun(S,"GunZapcoil",hand+dir*0.9,dir,2)
K.boy(S,hero+V(-9,0,3),300,{Waist=A(-10),Neck=A(4,68,0),RightShoulder=A(90,0,8),RightElbow=A(10),LeftShoulder=A(60,0,-10),LeftElbow=A(50),LeftHip=A(20,0,-12),LeftKnee=A(-25),RightHip=A(-12,0,12),RightKnee=A(-20)},"angry",{girl=true,scale=2.5})
pillar(S,1,hero.X-3,hero.Z,hero.Y,14,9)
local function beam(a,b,w,col) K.part(S,V(w,w,(b-a).Magnitude+w/2),CFrame.lookAt((a+b)/2,b),col,true) end
local function burst(p) for i=1,14 do local d=V(r:NextNumber(-1,1),r:NextNumber(0,1),r:NextNumber(-1,1)).Unit
 beam(p+d*1.5,p+d*r:NextNumber(4,8),0.6,i%2==0 and C(255,220,60) or C(255,255,255)) end
 K.part(S,V(4,4,4),CFrame.new(p),C(255,250,200),true,Enum.PartType.Ball) end
-- lightning: jagged and thick, from the blaster down into the crowd
local function bolt(a,b,w,col,seed)
 local q=Random.new(seed) local last=a
 for i=1,9 do local p=a:Lerp(b,i/9)+(i<9 and V(q:NextNumber(-2.6,2.6),q:NextNumber(-2,2),q:NextNumber(-2.6,2.6)) or Vector3.zero)
  beam(last,p,w,col) last=p end end
for k,to in {V(36,3,4),V(30,3,46),V(14,3,-32)} do
 bolt(muzzle,to,1.1,C(60,190,255),k) bolt(muzzle+(e-hero).Unit*1.4,to+(e-hero).Unit*1.4,0.45,C(245,255,255),k) bolt(muzzle,to+V(3,0,3),0.3,C(60,190,255),k+9) burst(to) end
K.part(S,V(3.4,3.4,3.4),CFrame.new(muzzle),C(225,250,255),true,Enum.PartType.Ball)
-- the horde closing in from every side
local kinds={"Gloopling","Sprout","Buzzer","Thornback","Snagroot"}
local n=0
for gx=-72,72,6.4 do for gz=-62,58,6.4 do
 local p=V(gx+r:NextNumber(-2,2),0,gz+r:NextNumber(-2,2))
 local dd=(math.abs(p.X-hero.X+3)<17 and math.abs(p.Z-hero.Z)<12) and 0 or 99
 local inRock=false
 for _,pl in AV.layout.platforms do if math.abs(p.X-pl.x)<pl.half+2 and math.abs(p.Z-pl.z)<pl.halfZ+2 and pl.travel==0 then inRock=true end end
 if dd>17 and not inRock and r:NextNumber()<0.8 then
  n+=1 K.monster(S,kinds[n%#kinds+1],p,hero,r:NextNumber(6,8),nil,{}) if n%25==0 then task.wait() end end end end
-- climbing the pillar
for i,q in {{-12,8},{-6,2},{0,10},{6,4},{11,9},{-10,0},{3,0},{12,1}} do
 K.monster(S,kinds[(i%5)+1],V(hero.X-3+q[1],q[2],hero.Z+10.5),V(hero.X-3+q[1],0,hero.Z-30),r:NextNumber(7,8),nil,{rot=A(24,0,r:NextNumber(-18,18)),line=BK}) end
local function front(name,u,v,d,frac,turn,lookU)
 K.monster(S,name,at(u,v,d),V(e.X+lookU,0,e.Z),frac*2*d*th,turn,{line=BK}) end
front("MagmaGolem",-0.82,-0.66,40,0.5,{Head=A(-12),Jaw=A(-24),ArmL=A(60),ArmR=A(95)},10)
front("Grimgrave",-0.42,-0.98,36,0.42,{Head=A(-14),Jaw=A(-26),ArmL=A(70),ArmR=A(70)},0)
front("Crystalisk",0.84,-0.66,40,0.5,{Head=A(-12),Jaw=A(-24),ArmL=A(95),ArmR=A(60)},-12)
task.wait(0.5) K.sweep()
workspace.CurrentCamera.FieldOfView=fov
local a,b=S.cf*e,S.cf*t
return K.cam(S,e,t).." n="..n
