-- Boss fight, seen from high behind the heroes, on the game's own Molten map. Needs ThumbTmp/Packs, ReplicatedStorage.Models
-- and ModuleScript `Kit` (kit29.luau without its floor line). Returns the camera.
local RS=game:GetService("ReplicatedStorage")
local Code=RS.Shared.ThumbTmpCode
local K=require(Code.Kit:Clone()) local V,A,C=Vector3.new,K.A,Color3.fromRGB
local r=Random.new(5) local BK=C(0,0,0)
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
local Worlds=require(RS.Shared.Worlds)
local idx for i,w in Worlds.list do if w.id=="Molten" then idx=i end end
require(game.StarterPlayer.StarterPlayerScripts.Client.Game.Anchors).build=function() return {} end
AV.build(idx,7,V(6000,500,-6000),1) workspace.Arena.Archivable=false
local S=K.scene(1) S.cf=CFrame.new(6000,500,-6000)
local e,t=V(7,60,94),V(0,2,-2)
local fov=46 local cam=CFrame.lookAt(e,t) local th=math.tan(math.rad(fov/2)) local asp=16/9
local function at(u,v,d) return cam:PointToWorldSpace(V(u*d*th*asp,v*d*th,-d)) end
local bp=V(2,0,-20)
K.monster(S,"Magmaw",bp,V(0,0,60),40,{Head=A(-14),Jaw=A(-30),ArmL=A(105),ArmR=A(80)},{line=BK})
for k,deg in {-150,-105,-62,-24,22,66,112,158} do
 local d=V(math.sin(math.rad(deg)),0,math.cos(math.rad(deg)))
 for i=1,13 do
  local p=bp+V(0,4,0)+d*(14+i*3.9)+V(r:NextNumber(-0.6,0.6),0,r:NextNumber(-0.6,0.6))
  local s=1.8+i*0.28
  K.part(S,V(s,s,s),CFrame.new(p),i%2==0 and C(255,110,20) or C(255,175,30),true,Enum.PartType.Ball)
  K.part(S,V(s*0.55,s*0.55,s*0.55),CFrame.new(p+(e-p).Unit*s*0.35),C(255,250,190),true,Enum.PartType.Ball) end end
local hx,hz,top=-21,40,18
pillar(S,idx,hx+5,hz,top,15,9)
K.boy(S,V(hx,top,hz),140,{Waist=A(-6,-20,0),Neck=A(0,-80,0),RightShoulder=A(100,0,0),RightElbow=A(6),LeftShoulder=A(82,0,30),LeftElbow=A(20),LeftHip=A(16,0,-10),LeftKnee=A(-14),RightHip=A(-18,0,12),RightKnee=A(-18)},"angry",{scale=3})
local boy=S.f:FindFirstChild("Boy")
local hand=S.cf:PointToObjectSpace(boy.RightHand.Position)
local dir=((bp+V(0,18,0))-hand).Unit
local muzzle=K.gun(S,"GunZapcoil",hand+dir*0.9,dir,2)
local function bolt(a,b,w,col,seed)
 local q=Random.new(seed) local last=a
 for i=1,12 do local p=a:Lerp(b,i/12)+(i<12 and V(q:NextNumber(-1,1),q:NextNumber(-1,1),q:NextNumber(-1,1)) or Vector3.zero)
  K.part(S,V(w,w,(p-last).Magnitude+w/2),CFrame.lookAt((last+p)/2,p),col,true) last=p end end
local hit=bp+V(-2,18,10)
bolt(muzzle,hit,0.8,C(225,248,255),3) bolt(muzzle,hit+V(3,2,0),0.4,C(60,190,255),8) bolt(muzzle,hit+V(-3,-2,1),0.4,C(60,190,255),12)
K.part(S,V(2.4,2.4,2.4),CFrame.new(muzzle),C(215,245,255),true,Enum.PartType.Ball)
K.part(S,V(5,5,5),CFrame.new(hit),C(215,245,255),true,Enum.PartType.Ball)
K.boy(S,V(hx+13,top,hz+1),262,{Waist=A(-18,20,0),Neck=A(6,82,0),RightShoulder=A(55,0,14),RightElbow=A(60),LeftShoulder=A(40,0,-20),LeftElbow=A(70),LeftHip=A(35,0,-10),LeftKnee=A(-45),RightHip=A(10,0,10),RightKnee=A(-35)},"shock",{girl=true,scale=2.6})
local small={"CinderImp","Scorchpup","ObsidianKnight","Bombrat","EmberBat"}
for i=1,90 do
 local p=V(r:NextNumber(-85,85),0,r:NextNumber(-55,55))
 if (p-bp).Magnitude>28 and not (math.abs(p.X-hx-4)<19 and math.abs(p.Z-hz)<14) and math.abs(p.X)<52 then
  K.monster(S,small[i%#small+1],p,V(hx,0,hz),r:NextNumber(5.5,7.5),nil,{}) end
 if i%20==0 then task.wait() end end
-- climbing the pillar
for i,q in {{-13,9},{-7,3},{-1,11},{6,5},{12,10},{17,2},{-15,1},{3,1},{14,0},{-4,0}} do
 K.monster(S,small[(i%4)+1],V(hx+5+q[1],q[2]+4,hz+10.5),V(hx+5+q[1],0,hz-30),r:NextNumber(6,7.5),nil,{rot=A(22,0,r:NextNumber(-18,18)),line=BK}) end
local function front(n,u,v,d,frac,turn,lookU)
 K.monster(S,n,at(u,v,d),V(e.X+lookU,0,e.Z),frac*2*d*th,turn,{line=BK}) end
front("Anvilhead",-0.86,-0.92,46,0.56,{Head=A(-12),Jaw=A(-24),ArmL=A(60),ArmR=A(100)},12)
front("MagmaGolem",0.82,-0.8,50,0.5,{Head=A(-12),Jaw=A(-24),ArmL=A(100),ArmR=A(50)},-16)
task.wait(0.5) K.sweep()
workspace.CurrentCamera.FieldOfView=fov
return K.cam(S,e,t)
