-- Scene 29 (tower stand). ThumbTmp setup as in README.md, with kit29.luau as `Kit`. Field of view 38; camera: local eye (22,50,28), target (-3.5,23.8,-1).
local F=workspace.ThumbTmp
local K=require(F.Kit) local V,A,C=Vector3.new,K.A,Color3.fromRGB
local BK=C(0,0,0)
local YE,OR,RD,PK,BL=C(255,205,30),C(255,140,20),C(240,85,35),C(240,70,150),C(40,190,235)
local r=Random.new(31) local n=0 local G=-20
local KINDS={{"Grimgrave",10},{"Crystalisk",6.5},{"ObsidianKnight",8.5},{"Krabkrush",8},{"DuneDog",7.5},{"Anglerfright",8},{"Snagroot",8},{"Cactoid",7.5},{"Boltbrute",9},{"HedgeHulk",9.5}}
local function mon(S,pos,at,scale,tilt,line)
 local q=KINDS[n%#KINDS+1] n+=1
 K.monster(S,q[1],pos,at,q[2]*scale*r:NextNumber(0.9,1.1),{Head=A(-22),Jaw=A(-28),ArmL=A(r:NextNumber(100,165)),ArmR=A(r:NextNumber(100,165))},{rot=A(tilt,0,r:NextNumber(-14,14)),line=line and BK or nil})
 if n%20==0 then task.wait() end end
local S=K.scene(29)
K.block(S,V(25,14,19),V(-12.5,G+7,-3.5),PK,3.6)
K.block(S,V(25,13,19),V(-12.5,G+20.5,-3.5),RD,3.6)
K.block(S,V(25,14,19),V(-12.5,G+34,-3.5),OR,3.6)
K.block(S,V(26,3.4,20),V(-12.5,22.3,-3.5),YE,3.6)
for x=-24,-6,6 do K.part(S,V(0.8,4.4,0.8),CFrame.new(x,26.2,-13),BL) end
K.part(S,V(19,0.9,0.9),CFrame.new(-15,28.6,-13),BL)
for z=-13,5,6 do K.part(S,V(0.8,4.4,0.8),CFrame.new(-24.5,26.2,z),BL) end
K.part(S,V(0.9,0.9,19),CFrame.new(-24.5,28.6,-4),BL)
for i=1,40 do local s=r:NextNumber(0.4,1.4)
 K.part(S,V(s,s*0.8,s),CFrame.new(r:NextNumber(-3,4),r:NextNumber(18,27),r:NextNumber(-2,9))*A(r:NextNumber(0,360),r:NextNumber(0,360),0),i%2==0 and YE or OR) end
K.boy(S,V(-6,24,1),66,{Waist=A(-24),Neck=A(8,-20,0),RightShoulder=A(70,0,-6),RightElbow=A(14),LeftShoulder=A(74,0,32),LeftElbow=A(24),LeftHip=A(68,0,-18),LeftKnee=A(-84),RightHip=A(-14,0,28),RightKnee=A(-42)},"angry",{scale=2.7})
local boy=S.f:FindFirstChild("Boy")
local dir=V(0.86,-0.3,0.3)
local muzzle=K.gun(S,"GunZapcoil",S.cf:PointToObjectSpace(boy.RightHand.Position)+dir.Unit*0.8,dir,1.8)
local function bolt(a,b,w,col,seed)
 local q=Random.new(seed) local last=a
 for i=1,9 do local p=a:Lerp(b,i/9)+(i<9 and V(q:NextNumber(-0.7,0.7),q:NextNumber(-0.7,0.7),q:NextNumber(-0.7,0.7)) or Vector3.zero)
  K.part(S,V(w,w,(p-last).Magnitude+w/2),CFrame.lookAt((last+p)/2,p),col,true) last=p end end
local hit=muzzle+V(6,-9,4)
bolt(muzzle,hit,0.35,C(225,248,255),3) bolt(muzzle,hit+V(2,1,-2),0.18,C(60,190,255),8) bolt(muzzle,hit+V(-2,-2,2),0.18,C(60,190,255),12)
K.part(S,V(1.5,1.5,1.5),CFrame.new(muzzle),C(215,245,255),true,Enum.PartType.Ball)
K.boy(S,V(-16.5,24,-2),40,{Waist=A(-58),Neck=A(50),RightShoulder=A(78,0,10),RightElbow=A(12),LeftShoulder=A(120,0,-18),LeftElbow=A(35),LeftHip=A(82,0,-8),LeftKnee=A(-95),RightHip=A(62,0,10),RightKnee=A(-100)},"shock",{girl=true,scale=2.35})
-- the horde climbing: both walls, big, hands reaching over the edge
for row=0,6 do
 local y=15.5-row*4.6 local out=1.5+row*0.35
 for i=0,3 do if not (row==0 and i>2) then mon(S,V(out+r:NextNumber(0,1.6),y+r:NextNumber(-1.3,1.3),-8+i*4.8+(row%2)*2.2),V(30,0,24),0.85,18,row<2) end end
 for i=0,4 do if not (row==0 and i>2) then mon(S,V(-1.5-i*4.6-(row%2)*2,y+r:NextNumber(-1.3,1.3),6+out+r:NextNumber(0,1.2)),V(12,0,40),0.85,18,row<2 and i<3) end end
 if row>2 then for i=0,3 do mon(S,V(out+3.5+r:NextNumber(0,2),y-2,-4+i*5),V(30,0,30),0.85,18,false) end end
end
local function tree(x,z) K.part(S,V(2,6,2),CFrame.new(x,G+3,z),C(150,90,45)) K.block(S,V(7,6,7),V(x,G+9,z),C(35,165,60),1.8) end
local function stand(x,z,h) K.block(S,V(3,h,3),V(x,G+h/2,z),PK,1.8) K.block(S,V(12,2.4,10),V(x,G+h+1.2,z),YE,2.4) end
for _,q in {{-62,-34,14},{-50,-70,20},{-24,-58,11},{-6,-86,18},{38,-62,16},{56,-34,11},{-84,-62,12},{20,-110,14}} do stand(q[1],q[2],q[3]) end
for _,q in {{-44,-28},{-70,-52},{-34,-90},{-14,-44},{14,-72},{58,-64},{-90,-30},{34,-96}} do tree(q[1],q[2]) end
for _,q in {{{-62,-34},{-50,-70}},{{-50,-70},{-24,-58}},{{-6,-86},{38,-62}}} do local a,b=V(q[1][1],G+13,q[1][2]),V(q[2][1],G+13,q[2][2])
 K.part(S,V(1.3,1.3,(a-b).Magnitude),CFrame.lookAt((a+b)/2,b),BL) end
K.monster(S,"MagmaGolem",V(30,G-1,-42),V(0,0,20),44,{Head=A(-16),Jaw=A(-24),ArmL=A(70),ArmR=A(95)},{line=BK})
local e,t=V(22,50,28),V(-3.5,22,-1)
local cam=CFrame.lookAt(e,t) local th=math.tan(math.rad(19))
local row,z=0,36
while z>=-260 do local x=-200+(row%2)*4.5 local gap=z<-110 and 11 or 8.5
 while x<=130 do local px,pz=x+r:NextNumber(-2.5,2.5),z+r:NextNumber(-2.5,2.5)
  local p=cam:PointToObjectSpace(V(px,G+4,pz))
  if p.Z<0 and math.abs(p.X)<-p.Z*th*2 and math.abs(p.Y)<-p.Z*th*1.3 and not (px>-30 and px<9 and pz>-18 and pz<13) and (px-30)^2+(pz+42)^2>17^2 then
   mon(S,V(px,G,pz),V(0,0,8),0.66,12,false) end
  x+=gap end
 z-=gap*0.95 row+=1 end
task.wait(0.5) K.sweep()
return K.cam(S,e,t).." n="..n

-- then, as a second run: pull the giant into frame
--[==[
local S=workspace.ThumbTmp.S29
local z=(CFrame.Angles(0,math.rad(28),0)*Vector3.new(-0.558,0,-0.399).Unit).Unit
local x=Vector3.new(0,1,0):Cross(z)
for _,m in S:GetChildren() do if m.Name=="MagmaGolem" and m:GetExtentsSize().Y>25 then m:ScaleTo(0.8) m:PivotTo(m:GetPivot()+x*-18+z*-4+Vector3.new(0,-2,0)) end end
return "ok"
]==]
