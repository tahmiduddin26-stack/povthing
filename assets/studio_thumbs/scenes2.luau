-- Scenes 23-25 (second batch; packs molten, hollow, reef, cosmos, sands, gardens, arsenal, in the style of the polished favourites). Same setup as scenes.luau.
local ONLY = {}
local F=workspace.ThumbTmp
local K=require(F.Kit) local V,A,C=Vector3.new,K.A,Color3.fromRGB
local BK,WH=C(0,0,0),C(255,255,255) local YE=C(255,205,30) local o={}
local function cam(S,e,t) table.insert(o,K.cam(S,e,t)) end
local job={}
job[23]=function(S) -- chase: he runs, she is left behind
 K.boy(S,V(-6,1.2,12),14,"run","shock")
 K.boy(S,V(6.5,0,3),-8,{Neck=A(28),Waist=A(-30),LeftShoulder=A(110,0,-4),LeftElbow=A(5),RightShoulder=A(100,0,4),RightElbow=A(5),LeftHip=A(-45),LeftKnee=A(-60),RightHip=A(30),RightKnee=A(-20)},"shock",{girl=true,tilt=A(20)})
 K.monster(S,"Magmaw",V(2,-2,-30),V(0,0,30),36,{Head=A(-18),Jaw=A(-24)},{line=BK})
 -- a mix of kinds: side bosses, a hand-picked front row, rows behind, flyers
 K.monster(S,"Nebulord",V(-30,0,-40),V(0,0,30),24,{Head=A(-18),Jaw=A(-22),ArmL=A(30),ArmR=A(30)},{line=BK})
 K.monster(S,"Krakhan",V(31,-2,-40),V(0,0,30),22,{Head=A(-12),Jaw=A(-15)},{line=BK})
 for _,q in {{"Boltbrute",-24,-6,10},{"Grimgrave",-16,-8,10},{"MagmaGolem",-9,-5,9},{"ObsidianKnight",-1,-9,8},{"Crystalisk",2.5,-3,5.5},{"DuneDog",12,-8,7},{"HedgeHulk",18,-6,9.5},{"Krabkrush",25,-7,8.5},{"Cactoid",-3.5,-2,5.5}} do
  K.monster(S,q[1],V(q[2],0,q[3]),V(0,0,30),q[4],{Head=A(-10),ArmL=A(40),ArmR=A(40)},{rot=A(-6),line=BK}) end
 local kinds={"MagmaGolem","ObsidianKnight","Boltbrute","Crystalisk","Grimgrave","Snagroot","DuneDog","Anglerfright"}
 local r=Random.new(11) local n=0
 for row=1,4 do for i=-6,6 do n+=1 K.monster(S,kinds[(n*3+row)%#kinds+1],V(i*8+(row%2)*4+r:NextNumber(-2,2),0,-10-row*9),V(0,0,40),r:NextNumber(6,9),{ArmL=A(50),ArmR=A(50)}) end task.wait() end
 for _,q in {{"EmberBat",-19,19,-20,6},{"Vulch",21,21,-22,6},{"EmberBat",30,13,-18,5}} do K.monster(S,q[1],V(q[2],q[3],q[4]),V(0,0,30),q[5],nil,{rot=A(-15),line=BK}) end
 cam(S,V(-1,6,35),V(0,11,0))
end
job[24]=function(S) -- back to back on one block
 K.block(S,V(13,5.2,10.4),V(0,2.6,0),YE)
 local function hold(yaw) return {LeftShoulder=A(40,0,-10),LeftElbow=A(60),RightShoulder=A(52,0,10),RightElbow=A(20),Neck=A(0,yaw,0)} end
 local b=K.boy(S,V(-2.6,5.2,0),-48,"aim","angry",{pose=hold(40)}) K.gun(S,b,"GunScatter",V(-1,0.08,0.6),1.5,V(-0.6,-0.8,0.6))
 local g=K.boy(S,V(2.6,5.2,0),48,"aim","angry",{pose=hold(-40),girl=true}) K.gun(S,g,"GunZapcoil",V(1,0.08,0.6),1.5,V(0.6,-2.1,0.6))
 local r=Random.new(9)
 for ring=0,3 do local R=15+ring*10 local c=math.floor(R*2*math.pi/11) for i=0,c-1 do local a=(i+ring*0.5)/c*math.pi*2
  local x,z=math.cos(a)*R,math.sin(a)*R
  local kinds={{"Grimgrave",10},{"Boltbrute",9},{"MagmaGolem",9},{"Crystalisk",6.5},{"ObsidianKnight",8.5},{"Krabkrush",8},{"DuneDog",7.5},{"HedgeHulk",9.5},{"Anglerfright",8},{"Snagroot",8},{"Cactoid",7.5}}
  local q=kinds[(i*4+ring)%#kinds+1]
  if z<13 then K.monster(S,q[1],V(x,0,z),V(0,0,0),q[2]*r:NextNumber(0.9,1.1),{Head=A(-10)},{line=ring<2 and BK or nil,rot=A(10)}) end end task.wait() end
 cam(S,V(0,13,27),V(0,11,0))
end
job[25]=function(S) -- selfie, not looking behind
 K.boy(S,V(-2.5,0,14),-6,"selfie","happy",{girl=true})
 K.boy(S,V(9,0,4),-30,"panic","shock")
 K.monster(S,"Chompzilla",V(1,-1,-14),V(-4,0,30),30,{Head=A(-12),Jaw=A(-30)},{line=BK,rot=A(-10)})
 cam(S,V(0,11,29),V(1,11.5,0))
end
for i,f in job do if #ONLY==0 or table.find(ONLY,i) then f(K.scene(i)) task.wait() end end
task.wait(0.5) K.sweep() table.sort(o) return table.concat(o,"\n")
