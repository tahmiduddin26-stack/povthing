-- The scenes behind assets/marketing/thumbs4 (01 was made by hand). Run in Studio's edit mode with workspace.ThumbTmp set up (README.md).
-- Set ONLY to the numbers to build. Returns the camera numbers for the screenshots.
local ONLY = {}
local F=workspace.ThumbTmp
local K=require(F.Kit) local V,A,C=Vector3.new,K.A,Color3.fromRGB
local BK,WH=C(0,0,0),C(255,255,255) local YE,BL,RD,PU=C(255,205,30),C(40,140,255),C(240,50,50),C(150,60,230) local o={}
local function cam(S,e,t) table.insert(o,K.cam(S,e,t)) end
local hold={RightShoulder=A(55,0,30),RightElbow=A(22),LeftShoulder=A(40,0,-10),LeftElbow=A(60)}
local job={}
job[2]=function(S)
 K.block(S,V(10.4,5.2,10.4),V(0,2.6,0),YE)
 local b=K.boy(S,V(0,5.2,0),-10,"aim","angry",{pose=hold}) K.gun(S,b,"GunBoomtube",V(-0.95,0.12,0.45),1.6,V(-1.2,-1.6,1))
 K.crowd(S,"Crystalisk",5,-150,150,12,-230,13,V(0,0,8),function(x,z) return V(x,0,z).Magnitude<14 or math.abs(x)>50-z*0.7 end)
 cam(S,V(0,16.5,25),V(0,12.6,0))
end
job[3]=function(S)
 K.boy(S,V(-5.5,0,8),30,"panic","shock")
 local m=K.monster(S,"Anglerfright",V(9,-1,0),V(-9,0,14),20,{Jaw=A(-20)},{line=BK,rot=A(-16)})
 local e,t=V(0,10,25),V(1.2,7.6,0) local c=C(38,14,70)
 K.brow(S,m,e,t,{760,235},{945,385},1.7,c) K.brow(S,m,e,t,{1325,195},{975,365},2.1,c)
 cam(S,e,t)
end
job[4]=function(S)
 K.monster(S,"Ashling",V(-22,0,6),V(0,0,40),8,nil,{line=BK,rot=A(-10)})
 K.monster(S,"Nebulord",V(15,0,-12),V(-6,0,34),36,{Head=A(-30),Jaw=A(-22),ArmL=A(25),ArmR=A(25)},{line=BK})
 K.boy(S,V(-6,0,8),25,"panic","shock")
 cam(S,V(-2,13,42),V(-1,15.5,0))
end
job[5]=function(S)
 K.monster(S,"Krakhan",V(9,-2,-8),V(-6,0,30),30,{Head=A(-12),Jaw=A(-15)},{line=BK})
 K.boy(S,V(-12,17,6),20,"fall","shock",{mid=true,tilt=A(0,0,14)})
 local T=Instance.new("Model") T.Name="Arm"
 local pts={V(8,-1,-4),V(-2,0,8),V(-12,2,11),V(-20,6,9),V(-20,12,4),V(-15,14.6,1.5)}
 for i=0,26 do local a=i/26*math.pi*2*1.35-2.2 table.insert(pts,V(-11.8+math.cos(a)*3.5,14.8+i*0.10,6+math.sin(a)*3.1)) end
 local dense={} for i=1,#pts-1 do local p0,p1,p2,p3=pts[math.max(1,i-1)],pts[i],pts[i+1],pts[math.min(#pts,i+2)] local n=math.max(2,math.ceil((p2-p1).Magnitude/0.17)) for k=0,n-1 do local t=k/n table.insert(dense,0.5*((2*p1)+(p2-p0)*t+(2*p0-5*p1+4*p2-p3)*t*t+(3*p1-p0-3*p2+p3)*t*t*t)) end end
 for i,p in dense do local d=4.6-3.2*(i/#dense)^0.6 local q=K.part(S,V(d,d,d),p,C(140,60,215),nil,Enum.PartType.Ball) q.Parent=T
  if i%24==0 and i<#dense*0.55 then local r=K.part(S,V(d*.42,d*.42,d*.42),p+V(0.1,0.12,0.42).Unit*d*0.4,C(245,240,235),nil,Enum.PartType.Ball) r.Parent=T end end
 T.Parent=S.f K.line(T,BK)
 cam(S,V(-2,12,38),V(-1,14,0))
end
job[6]=function(S)
 for i,q in {{-15,2.6,C(165,170,180),"GunPopper",1.3},{-1,5.2,BL,"GunBuzz",2},{14,7.8,YE,"GunStarcannon",3.6}} do
  K.block(S,V(10.4,q[2],10.4),V(q[1],q[2]/2,0),q[3])
  local b=K.boy(S,V(q[1],q[2],0),-10,i==3 and "lift" or "aim",i==1 and "down" or "grin",i<3 and {pose=hold} or nil)
  if i<3 then K.gun(S,b,q[4],V(-0.95,0.15,0.5),q[5]) else K.item(S,q[4],S.cf*CFrame.new(q[1],q[2]+9.3,0)*A(0,-105,0),q[5],WH) end
 end
 cam(S,V(0,16,40),V(-0.5,12.3,0))
end
job[7]=function(S)
 for i,q in {{-15,BL,"ArmBoomerang",A(60,20,0),2.7},{0,C(40,200,60),"ArmTurret",A(0,205,0),3},{15,PU,"ArmBlackHole",A(35,0,0),2.8}} do
  K.block(S,V(10.4,5.2,10.4),V(q[1],2.6,-4),q[2]) K.item(S,q[3],S.cf*CFrame.new(q[1],i==2 and 5.4 or 10,-4)*q[4],q[5],WH)
 end
 K.boy(S,V(-7.5,0,10),165,"point","shock",{pose={RightShoulder=A(150,0,10),RightElbow=A(95),LeftShoulder=A(5,0,-14)}})
 cam(S,V(0,14,31),V(0,9.6,0))
end
job[8]=function(S)
 local m=K.monster(S,"Nebulord",V(10,0,-14),V(-6,0,34),37,{Head=A(-26),Jaw=A(-22),ArmL=A(25),ArmR=A(25)},{line=RD,paint=C(0,0,0)})
 for _,p in m:GetChildren() do if p:IsA("BasePart") then p.Material=Enum.Material.Neon end end
 local e,t=V(-2,11,38),V(-1,14.5,0)
 K.brow(S,m,e,t,{1000,200},{1055,232},1.5,C(255,225,30),true,0.4) K.brow(S,m,e,t,{1165,190},{1098,230},1.5,C(255,225,30),true,0.4)
 K.boy(S,V(-12,0,10),62,"point","shock",{pose={RightShoulder=A(20,0,24),LeftShoulder=A(100,0,-6)}})
 cam(S,e,t)
end
job[9]=function(S)
 K.block(S,V(10.4,15.6,10.4),V(-11,7.8,6),YE)
 K.boy(S,V(-11,15.6,7),14,"point","grin",{pose={RightShoulder=A(20,0,14),LeftShoulder=A(85,0,-62),LeftElbow=A(6)}})
 K.boy(S,V(8,17,3),-10,"fall","shock",{girl=true,mid=true,tilt=A(0,0,-24)})
 K.crowd(S,"Ashling",6.4,-80,80,16,-120,12,V(8,0,3),function(x,z) return V(x+11,0,z-6).Magnitude<10 end)
 cam(S,V(0,22,32),V(0,14.8,0))
end
job[10]=function(S)
 local b=K.boy(S,V(1,1,7),-4,"aim","angry",{pose={RightShoulder=A(58,0,26),RightElbow=A(10),LeftShoulder=A(40,0,-10),LeftElbow=A(60)}}) K.block(S,V(400,1,60),V(0,0.5,0),K.GREEN) K.gun(S,b,"GunFrostray",V(0.1,0.12,1),1.3,V(-0.6,-0.6,0))
 local e=V(0,8,26) local z0=e.Z-6
 for i=0,159 do local a=i/160*math.pi*2 local r=K.part(S,V(3.4,3.4,3.4),V(math.cos(a)*6,8+math.sin(a)*3.85,z0),C(125,12,34),nil,Enum.PartType.Ball) r.CastShadow=false r.Material=Enum.Material.Fabric end
 for i=0,17 do local a=(i+0.5)/18*math.pi*2 local c,q=math.cos(a),math.sin(a) if math.abs(c)<0.95 then
  local up=q>0 local ln=(i%2==0) and 2 or 1.35 local by=8+q*2.35 local p=K.part(S,V(0.5,0.5,0.5),V(c*4.35,by+(up and -ln*0.32 or ln*0.32),z0+0.9),C(255,250,232),up and A(180,0,0) or nil) p.CastShadow=false local m=Instance.new("SpecialMesh") m.MeshType=Enum.MeshType.FileMesh m.MeshId="rbxassetid://1033714" m.Scale=V(0.4,ln/1.6,0.4) m.Parent=p end end
 K.oval(S,S.f,S.cf*CFrame.new(0,5.3,z0+1.2),V(4.4,1.3,3),C(235,80,120))
 cam(S,e,V(0,8,0))
end
job[11]=function(S)
 K.block(S,V(7.8,20.8,7.8),V(0,10.4,0),YE) K.boy(S,V(0,20.8,0),6,"panic","shock")
 local r=Random.new(4)
 for l=0,4 do local rad=8+(4-l)*4.4 for ring=0,(l<4 and 1 or 0) do local n=math.floor((rad-ring*3)*0.95) for i=0,n-1 do local a=(i+l*0.4)/n*math.pi*2 local R=rad-ring*4
   K.monster(S,(i+l)%2==0 and "ObsidianKnight" or "Ashling",V(math.cos(a)*R,l*3.5+r:NextNumber(-0.5,0.5),math.sin(a)*R*0.8),V(math.cos(a)*R*0.3,0,60),6,{ArmL=A(120),ArmR=A(130)},{rot=A(r:NextNumber(4,14),0,r:NextNumber(-14,14))}) end task.wait() end end
 cam(S,V(0,17,44),V(0,14.8,0))
end
job[12]=function(S)
 local b=K.boy(S,V(-6,0,11),168,"aim","angry") K.gun(S,b,"GunBoomtube",V(0.5,0.03,-1),1.8,V(0.4,-0.6,0))
 local hit=V(4,5,-30)
 for i,q in {{-15,8},{-10,18},{3,21}} do K.monster(S,"ObsidianKnight",hit+V(q[1],q[2],i%2*4),V(0,0,30),8,{ArmL=A(120),ArmR=A(120)},{rot=A(20,0,i*55-150),line=BK}) end
 K.crowd(S,"ObsidianKnight",7,-120,120,-22,-190,13,V(-4,0,20),function(x,z) return V(x-4,0,z+30).Magnitude<15 or math.abs(x)>40-z*0.7 end)
 K.monster(S,"Nebulord",V(50,0,-90),V(-4,0,20),52,{Head=A(-22),Jaw=A(-22),ArmL=A(40),ArmR=A(40)},{line=BK})
 cam(S,V(-1,13,29),V(1.5,10.5,0))
end
job[13]=function(S)
 K.item(S,"GunBoomtube",S.cf*CFrame.new(4.4,4.6,19.5)*A(7,14,0),1.25,WH)
 local e,t=V(0,9,26),V(0,10.6,0)
 local m=K.monster(S,"Crystalisk",V(-3.4,8,13),V(0,0,26),5.2,{LegL=A(50),LegR=A(50)},{line=BK,rot=A(-24,0,10)})
 local n=K.monster(S,"Crystalisk",V(8,12,2),V(0,0,26),5,{LegL=A(50),LegR=A(50)},{line=BK,rot=A(-24,0,-16)})
 local c=C(20,16,70)
 K.brow(S,m,e,t,{455,325},{650,440},0.5,c) K.brow(S,m,e,t,{845,365},{672,460},0.5,c) K.brow(S,n,e,t,{1108,298},{1198,335},0.5,c) K.brow(S,n,e,t,{1285,258},{1200,325},0.5,c)
 K.crowd(S,"ObsidianKnight",7,-120,120,0,-190,13,V(0,0,26),function(x,z) return math.abs(x)>34-z*0.7 end)
 K.monster(S,"Magmaw",V(3,-3,-62),V(0,0,30),52,{Head=A(-34),Jaw=A(-16)},{line=BK})
 cam(S,e,t)
end
job[14]=function(S)
 K.boy(S,V(-4,0,12),4,"selfie","grin")
 K.monster(S,"Krakhan",V(8,-4,-10),V(-2,0,24),30,{Head=A(-14),Jaw=A(-15)},{line=BK})
 cam(S,V(0,8,25),V(0.5,10,0))
end
job[15]=function(S)
 K.block(S,V(18.2,20.8,15.6),V(8,10.4,-4),YE)
 K.boy(S,V(7,22.6,3.4),0,{Neck=A(62),RightShoulder=A(98,0,6),RightElbow=A(4),LeftShoulder=A(120,0,-55),LeftElbow=A(60),LeftHip=A(-4,0,-10),RightHip=A(-4,0,10)},"shock",{girl=true,mid=true,tilt=A(82)})
 K.boy(S,V(1.2,13.6,8),10,{Neck=A(14),LeftShoulder=A(174,0,-8),RightShoulder=A(95,0,62),RightElbow=A(20),LeftHip=A(20,0,-12),LeftKnee=A(-40),RightHip=A(45,0,14),RightKnee=A(-60)},"shock",{mid=true})
 K.crowd(S,"ObsidianKnight",6,-80,80,18,-110,11,V(0,0,7),function(x,z) return x>-3 and x<19 and z<8 and z>-14 end,6,{rot=A(8)})
 cam(S,V(-5,19,32),V(2,14.6,0))
end
job[16]=function(S)
 local red=C(235,30,35)
 K.boy(S,V(-1,1.5,10),-6,"run","shock",{line=BL})
 for _,q in {{"Boltbrute",-15,-4,11},{"Grimgrave",13,-7,14},{"Nebulord",0,-20,25},{"ObsidianKnight",-9,-9,8},{"Anglerfright",19,2,8},{"Ashling",-20,3,8},{"Crystalisk",8,1,5}} do K.monster(S,q[1],V(q[2],0,q[3]),V(-1,0,22),q[4],{Head=A(-14)},{paint=red,line=C(120,0,0)}) end
 cam(S,V(0,11,31),V(0,9.2,0))
end
job[17]=function(S)
 S.f:ClearAllChildren()
 local r=17 K.part(S,V(r*2,r*2,r*2),V(0,0,0),K.GREEN,nil,Enum.PartType.Ball)
 local b=K.boy(S,V(0,r-0.3,0),-10,"aim","angry",{pose=hold}) K.gun(S,b,"GunBoomtube",V(-0.95,0.12,0.45),1.5,V(-1.2,-1.6,1))
 for i,q in {{-34,4},{-58,18},{-84,6},{36,4},{60,18},{86,6},{-38,42},{38,42},{0,50}} do
  local at=A(0,0,-q[1])*A(q[2],0,0)*CFrame.new(0,r-0.3,0)
  K.monster(S,i%2==0 and "ObsidianKnight" or "Ashling",V(0,0,0),nil,7,{ArmL=A(100),ArmR=A(100)},{at=at*A(0,180,0),line=BK}) end
 for _,q in {{-20,-34},{20,-34},{72,-20},{-72,-20}} do local at=A(0,0,-q[1])*A(q[2],0,0)*CFrame.new(0,r,0)
  local t=K.block(S,V(2,6,2),V(0,0,0),C(130,75,35)) t.CFrame=S.cf*at*CFrame.new(0,3,0) local l=K.block(S,V(7.8,7.8,7.8),V(0,0,0),C(30,160,50)) l.CFrame=S.cf*at*CFrame.new(0,9,0) end
 cam(S,V(0,20,48),V(0,12.5,0))
end
job[18]=function(S)
 local names={"Magmaw","Krakhan","Anglerfright","Boltbrute","Ashling","Grimgrave","ObsidianKnight","Nebulord"}
 local cols={C(255,150,30),C(40,190,255),C(255,90,180),C(90,220,80),C(255,215,40),C(150,80,240),C(240,60,60),C(120,125,140)}
 local tall={9.2,9,8.4,8.6,8.4,8.6,8.4,9}
 for i=1,8 do local cx,cy=((i-1)%4-1.5)*13,i<=4 and 13 or 0
  K.block(S,V(13,13,2.6),V(cx,cy+6.5,-9),cols[i]) K.block(S,V(13,1.3,10.4),V(cx,cy+0.65,-4),cols[i])
  for _,sx in {-6.25,6.25} do local w=K.part(S,V(0.7,13,10.4),V(cx+sx,cy+6.5,-4),WH) end K.part(S,V(13,0.7,10.4),V(cx,cy+12.9,-4),WH)
  local m=K.monster(S,names[i],V(cx,cy+1.3,-3.5),V(cx*0.5,0,40),tall[i],{Head=A(-16),Jaw=A(-10)},i==8 and {paint=BK} or {line=BK})
  if i==8 then for _,p in m:GetChildren() do p.Material=Enum.Material.Neon end end
 end
 K.boy(S,V(9.5,0,9.5),40,"point","shock",{pose={LeftShoulder=A(100,0,-10),RightShoulder=A(15,0,20)}})
 cam(S,V(0,14,40),V(0,12.6,0))
end
job[19]=function(S)
 S.f:ClearAllChildren()
 K.block(S,V(10.4,18.2,10.4),V(-15,0,4),K.GREEN) K.boy(S,V(-15,9.1,4),62,"stand","shock",{pose={LeftShoulder=A(60,0,-30),RightShoulder=A(60,0,30),LeftElbow=A(40),RightElbow=A(40)}})
 K.monster(S,"Grimgrave",V(52,-62,-120),V(-10,0,10),150,{Head=A(-16),Jaw=A(-26)})
 cam(S,V(-2,17,38),V(-1,18.5,0))
end
job[20]=function(S)
 local cols={RD,C(255,140,30),YE,BL}
 for i,q in {{-19,5.2},{-8.5,10.4},{3,15.6},{16,20.8}} do K.block(S,V(i==4 and 13 or 7.8,q[2],i==4 and 10.4 or 7.8),V(q[1],q[2]/2,0),cols[i]) end
 K.item(S,"LootChestGold",S.cf*CFrame.new(16,20.8,0)*A(0,205,0),2.7,WH)
 K.boy(S,V(-3.2,21,1),48,"run","grin",{mid=true,tilt=A(0,0,-10)})
 for i=0,8 do local a=i/8*math.pi K.item(S,"LootCoin",S.cf*CFrame.new(16+math.cos(a)*(7+i%3),27+math.sin(a)*7,i%3-1)*A(90,i*40,20),1.5) end
 K.crowd(S,"ObsidianKnight",6.5,-80,80,16,-120,12,V(-3,0,6),function(x,z) return z<8 and z>-9 and x>-26 and x<25 end)
 cam(S,V(-1,16,42),V(-1,16.4,0))
end
job[21]=function(S)
 K.block(S,V(13,15.6,10.4),V(-12.5,7.8,0),C(150,92,45))
 K.boy(S,V(-9.5,0,9.6),18,"stand","grin",{pose={RightShoulder=A(30,0,50),LeftShoulder=A(150,0,14),LeftElbow=A(80)}})
 K.monster(S,"Boltbrute",V(5,0,-7),V(30,0,0),13,{Head=A(-10,30,0)},{line=BK}) K.monster(S,"ObsidianKnight",V(12,0,3),V(20,0,30),8.5,nil,{line=BK}) K.monster(S,"Grimgrave",V(20,0,-10),V(-5,0,-60),15,{Head=A(0,-110,0)},{line=BK})
 cam(S,V(0,11,32),V(0.5,8.6,0))
end
job[22]=function(S)
 K.block(S,V(7.8,2.6,7.8),V(0,1.3,0),YE)
 K.boy(S,V(0,2.6,0),0,"panic","shock",{pose={Neck=A(42),Waist=A(8),LeftShoulder=A(120,0,-40),RightShoulder=A(120,0,40)}})
 local n=0 for ring=0,5 do local R=13.5+ring*8.5 local c=math.floor(R*2*math.pi/8.6) for i=0,c-1 do local a=(i+ring*0.5)/c*math.pi*2 K.monster(S,ring%2==0 and "Crystalisk" or "Ashling",V(math.cos(a)*R,0,math.sin(a)*R),V(0,0,0),ring%2==0 and 5 or 6.5,{ArmL=A(80),ArmR=A(80)},{rot=A(16)}) end task.wait() end
 cam(S,V(0,40,21),V(0,2,1.5))
end
for i,f in job do if #ONLY==0 or table.find(ONLY,i) then f(K.scene(i,i==16 and C(236,239,245) or nil)) task.wait() end end
task.wait(0.5) K.sweep() table.sort(o) return table.concat(o,"\n")
