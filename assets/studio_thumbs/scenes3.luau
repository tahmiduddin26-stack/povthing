-- Scenes 26-28 (third batch: high camera, crowded, clear danger). Same setup as scenes.luau.
-- No sky in these, so post.py is not needed: crop the 1744x1080 capture to 16:9 and resize to 1920x1080.
local ONLY = {}
local F=workspace.ThumbTmp
local K=require(F.Kit) local V,A,C=Vector3.new,K.A,Color3.fromRGB
local BK,WH=C(0,0,0),C(255,255,255) local YE=C(255,205,30) local o={}
local function cam(S,e,t) table.insert(o,K.cam(S,e,t)) end
local KINDS={{"Grimgrave",10},{"Boltbrute",9},{"MagmaGolem",9},{"Crystalisk",6.5},{"ObsidianKnight",8.5},{"Krabkrush",8},{"DuneDog",7.5},{"HedgeHulk",9.5},{"Anglerfright",8},{"Snagroot",8},{"Cactoid",7.5}}
-- mixed crowd on a jittered grid, every monster facing `at`
local function horde(S,x0,x1,z0,z1,gap,at,skip,seed)
 local r=Random.new(seed) local n,row=0,0 local z=z0
 while z>=z1 do local x=x0+(row%2)*gap/2
  while x<=x1 do local px,pz=x+r:NextNumber(-1.2,1.2),z+r:NextNumber(-1.2,1.2)
   if not (skip and skip(px,pz)) then local q=KINDS[(n*4+row)%#KINDS+1] n+=1
    K.monster(S,q[1],V(px,0,pz),at,q[2]*r:NextNumber(0.85,1.1),{Head=A(-22),Jaw=A(-24),ArmL=A(r:NextNumber(50,120)),ArmR=A(r:NextNumber(50,120))},{rot=A(16),line=n<=8 and BK or nil})
    if n%20==0 then task.wait() end end
   x+=gap end
  z-=gap row+=1 end end
local function redhair(g) for _,q in g:GetChildren() do if q:IsA("Accessory") then local h=q.Handle h.TextureID="" h.Color=C(215,70,30)
 for _,x in h:GetChildren() do if x:IsA("SurfaceAppearance") then x:Destroy() elseif x:IsA("SpecialMesh") then x.TextureId="" end end end end end
-- a pointed tooth: two wedges back to back, seen flat by the camera
local function tooth(S,cf,x,y,d,w,h,up)
 for _,side in {-1,1} do local p=Instance.new("WedgePart") p.Anchored=true p.CanCollide=false p.CastShadow=false p.Material=Enum.Material.SmoothPlastic p.Color=C(255,250,225)
  p.Size=V(0.4,h,w/2) p.CFrame=cf*CFrame.new(x+side*w/4,y,-d)*CFrame.Angles(0,math.rad(-90*side),0)*CFrame.Angles(0,0,up and 0 or math.pi) p.Parent=S.f end end
local job={}
job[26]=function(S) -- seen from inside a giant mouth
 local eye,tgt=V(0,24,30),V(0,6,0)
 K.boy(S,V(0,0,9),0,"panic","shock",{scale=2.5,pose={Neck=A(26),Waist=A(8)}})
 horde(S,-36,36,0,-46,9,V(0,0,30),function(x,z) return math.abs(x)<9 and z>-7 end,26)
 for _,q in {{"Krabkrush",-15,9,8},{"DuneDog",15,9,8},{"Crystalisk",-11,13,6},{"Cactoid",11,13,7}} do
  K.monster(S,q[1],V(q[2],0,q[3]),V(0,0,14),q[4],{Head=A(-22),Jaw=A(-24),ArmL=A(100),ArmR=A(100)},{rot=A(14),line=BK}) end
 local cf=CFrame.lookAt(S.cf*eye,S.cf*tgt)
 local d=9 local half=d*math.tan(math.rad(25)) local wide=half*1.62
 for i=-5,5 do local x=i*wide/5.2 local bend=(i/5)^2
  tooth(S,cf,x,half*(0.95-0.42*bend),d,wide/5,half*(0.34+0.12*(i%2)),false)
  tooth(S,cf,x,-half*(0.97-0.36*bend),d,wide/5,half*(0.24+0.1*((i+1)%2)),true)
  for _,s in {1,-1} do K.oval(S,S.f,cf*CFrame.new(x,s*half*(1.2-(s>0 and 0.42 or 0.36)*bend),-d-0.3),V(wide/3.6,half*0.42,0.6),C(150,25,70)) end end
 K.oval(S,S.f,cf*CFrame.new(0,-half*1.12,-d-0.6),V(wide*1.1,half*0.55,1),C(240,75,110))
 K.lamp(S,V(0,20,22),2,30) cam(S,eye,tgt)
end
job[27]=function(S) -- over the edge: tall block, a heap climbing for his feet, a sea behind (field of view 39; capture target was y 18.5)
 local r=Random.new(27) local n=0
 local function mon(pos,at,scale,tilt,line)
  local q=KINDS[n%#KINDS+1] n+=1
  K.monster(S,q[1],pos,at,q[2]*scale*r:NextNumber(0.9,1.1),{Head=A(-22),Jaw=A(-26),ArmL=A(r:NextNumber(80,140)),ArmR=A(r:NextNumber(80,140))},{rot=A(tilt,0,r:NextNumber(-12,12)),line=line and BK or nil})
  if n%20==0 then task.wait() end
 end
 K.block(S,V(14,23,11),V(-7,11.5,-2),YE)
 local g=K.boy(S,V(-3.8,23,0),62,{Waist=A(-58),Neck=A(46,-14,0),RightShoulder=A(100,0,4),RightElbow=A(5),LeftShoulder=A(-30,0,-30),LeftElbow=A(40),LeftHip=A(95,0,-8),LeftKnee=A(-105),RightHip=A(55,0,8),RightKnee=A(-110)},"shock",{girl=true,scale=1.9})
 redhair(g)
 local b=K.boy(S,V(5,14,0),-10,"hang","shock",{mid=true,scale=1.9,pose={Neck=A(30),Waist=A(-4),RightShoulder=A(165,0,-22),RightElbow=A(5),LeftShoulder=A(60,0,-75),LeftElbow=A(30),LeftHip=A(20,0,-18),LeftKnee=A(-45),RightHip=A(50,0,14),RightKnee=A(-65)}})
 local shift=g.RightHand.Position-b.RightHand.Position
 for _,q in b:GetDescendants() do if q:IsA("BasePart") then q.CFrame+=shift end end
 local feet=S.cf:PointToObjectSpace((b.LeftFoot.Position+b.RightFoot.Position)/2)
 local heap=V(feet.X,0,feet.Z+1)
 for t,q in {{0,10.5,13,1.05},{0,5.5,7,1},{4.6,6.5,9,0.95},{8.4,3.2,5,0.85}} do
  local y,R,count,s=table.unpack(q)
  for i=0,count-1 do local a=(i+t*0.4)/count*math.pi*2
   local x,z=heap.X+math.cos(a)*R,heap.Z+math.sin(a)*R
   if x>2 or z>5.5 then mon(V(x,y,z),V(feet.X,0,feet.Z),s,y>0 and 26 or 18,t>=3 and i%2==0) end
  end
 end
 mon(V(feet.X+1.5,math.max(0,feet.Y-9),feet.Z-1),V(feet.X,0,feet.Z+8),0.9,24,true)
 for _,q in {{-11,3,4.6},{-6,9,4.4},{-10,13,4.4},{-3,2,5}} do mon(V(q[1],q[2],q[3]),V(q[1],0,-20),0.8,-12,false) end
 for _,q in {{1.2,6,-4},{1,11,-6}} do mon(V(q[1],q[2],q[3]),V(-20,0,q[3]),0.8,-12,false) end
 local row,z=0,34
 while z>=-140 do
  local gap=z<-50 and 11 or 8
  local x=-95+(row%2)*gap/2
  while x<=95 do
   local px,pz=x+r:NextNumber(-1.5,1.5),z+r:NextNumber(-1.5,1.5)
   local onBlock=px>-18 and px<4 and pz<8 and pz>-12
   local inHeap=(px-heap.X)^2+(pz-heap.Z)^2<15^2
   if not onBlock and not inHeap and math.abs(px)<38+(34-pz)*0.6 then mon(V(px,0,pz),V(3,0,6),0.95,16,false) end
   x+=gap
  end
  z-=gap*0.95 row+=1
 end
 cam(S,V(10,44,36),V(0,19,0))
end
job[28]=function(S) -- your own view: sneakers on the edge, monsters below
 K.block(S,V(8,12,8),V(0,6,-4),YE)
 local b=K.boy(S,V(0,12,-1),0,{Waist=A(-14),Neck=A(-20),RightShoulder=A(48,0,16),RightElbow=A(18),LeftShoulder=A(20,0,-62),LeftElbow=A(20),LeftHip=A(6,0,-10),RightHip=A(6,0,10),LeftKnee=A(-6),RightKnee=A(-6)},"angry")
 K.gun(S,b,"GunScatter",V(-0.12,-0.55,1),1.4,V(0,0.1,0.3))
 for _,q in b:GetChildren() do if q:IsA("Accessory") or q.Name=="Head" or (q.ClassName=="Part" and q.Name~="HumanoidRootPart") then q:Destroy() end end
 horde(S,-28,28,28,-8,7.5,V(0,14,-1),function(x,z) return math.abs(x)<5 and z<3 end,28)
 cam(S,V(0,23.5,2),V(0,0,6))
end
for i,f in job do if #ONLY==0 or table.find(ONLY,i) then f(K.scene(i)) task.wait() end end
task.wait(0.5) K.sweep() table.sort(o) return table.concat(o,"\n")
