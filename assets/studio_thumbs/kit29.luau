-- Kit used for scene29.luau (ModuleScript `Kit` in workspace.ThumbTmp).
local K={}
local Rigs=require(game:GetService("ReplicatedStorage").Shared.Rigs)
local root=workspace.ThumbTmp local packs=root.Packs
local rad,V,C=math.rad,Vector3.new,Color3.fromRGB
local W,BLK=C(255,255,255),C(0,0,0)
local z=(CFrame.Angles(0,rad(28),0)*V(-0.558,0,-0.399).Unit).Unit
local x=V(0,1,0):Cross(z)
function K.A(a,b,c) return CFrame.Angles(rad(a or 0),rad(b or 0),rad(c or 0)) end
local A=K.A
function K.block(S,size,pos,col,studs)
 local p=workspace.Baseplate:Clone() p.Anchored=true p.Size=size p.Color=col p.CFrame=S.cf*CFrame.new(pos)
 local t=p:FindFirstChildOfClass("Texture") t.Texture="rbxassetid://97312918832868" t.StudsPerTileU=studs or 2.6 t.StudsPerTileV=studs or 2.6 t.Transparency=0
 if size.Y>1.5 then for _,face in {"Front","Back","Left","Right"} do local c=t:Clone() c.Face=Enum.NormalId[face] c.Parent=p end end
 p.Parent=S.f return p end
function K.part(S,size,cf,col,neon,shape)
 local p=Instance.new("Part") p.Anchored=true p.CanCollide=false p.Material=neon and Enum.Material.Neon or Enum.Material.SmoothPlastic p.Color=col
 if shape then p.Shape=shape end p.Size=size p.CFrame=S.cf*cf p.Parent=S.f return p end
function K.scene(i)
 local n=string.format("S%02d",i) if root:FindFirstChild(n) then root[n]:Destroy() end
 local f=Instance.new("Folder") f.Name=n f.Parent=root
 local o=V(6000+(i%6)*3500,500,6000+(i//6)*3500)
 local S={f=f,cf=CFrame.fromMatrix(o,x,V(0,1,0),z),i=i}
 for ix=-2,2 do for iz=-2,1 do K.block(S,V(400,2,400),V(ix*400,-21,iz*400+150),C(70,190,60)) end end
 return S end
function K.oval(S,parent,cf,size,col)
 local p=Instance.new("Part") p.Anchored=true p.CanCollide=false p.CastShadow=false p.Material=Enum.Material.SmoothPlastic p.Color=col p.Size=size
 local m=Instance.new("SpecialMesh") m.MeshType=Enum.MeshType.Sphere m.Parent=p p.CFrame=cf p.Parent=parent return p end
function K.line(m,col,fill,ft)
 local h=Instance.new("Highlight") h.FillTransparency=ft or 1 h.FillColor=fill or W h.OutlineColor=col h.OutlineTransparency=0 h.DepthMode=Enum.HighlightDepthMode.Occluded h.Adornee=m h.Parent=m end
function K.monster(S,name,pos,look,h,turn,o)
 o=o or {} local rig=Rigs.models[name] local k=h/rig.height
 local at=S.cf*CFrame.new(pos)
 if look then at=CFrame.lookAt(at.Position,(S.cf*CFrame.new(look.X,pos.Y,look.Z)).Position) end
 at*=(o.rot or CFrame.identity)
 local g=Instance.new("Model") g.Name=name
 local function joint(piece) local d=rig.pieces[piece] local t=turn and turn[piece] or CFrame.identity
  local own=CFrame.new(d.joint)*t*CFrame.new(-d.joint) return d.parent and joint(d.parent)*own or own end
 for piece,d in rig.pieces do
  local src=packs[rig.set]:FindFirstChild(name.."__"..piece,true)
  if src then local p=src:Clone() p.Anchored=true p.CanCollide=false p.Color=W p.Material=Enum.Material.SmoothPlastic p.Size=d.size*k
   local c=joint(piece)*CFrame.new(d.center) p.CFrame=at*(c.Rotation+c.Position*k) p.Parent=g end
 end
 g.Parent=S.f if o.line then K.line(g,o.line) end return g end
local function face(S,m,h,kind)
 local s=h.Size.X/2
 local function ov(x,y,z,w,hh,col,yaw,roll) K.oval(S,m,h.CFrame*CFrame.new(x*s,y*s,-z*s)*A(0,yaw or 0,roll or 0),V(w*s,hh*s,0.07*s),col) end
 local big=kind=="shock"
 for _,q in {-1,1} do
  ov(q*0.37,0.13,0.92,big and 0.5 or 0.42,big and 0.62 or 0.46,BLK,-q*20) ov(q*0.37,0.13,0.95,big and 0.42 or 0.34,big and 0.54 or 0.38,W,-q*20) ov(q*0.37,0.11,0.985,0.13,0.17,BLK,-q*20)
  if big then ov(q*0.38,0.55,0.9,0.34,0.08,BLK,-q*18,-q*16) else ov(q*0.36,0.4,0.98,0.56,0.14,BLK,-q*18,q*24) end end
 if big then ov(0,-0.45,1.0,0.5,0.62,BLK) ov(0,-0.6,1.035,0.34,0.2,C(230,50,70)) else ov(0,-0.45,1.0,0.64,0.32,BLK) ov(0,-0.45,1.03,0.54,0.2,W) end
end
function K.boy(S,pos,yaw,pose,kind,o)
 o=o or {}
 local d=Instance.new("HumanoidDescription")
 d.HairAccessory="63690008" d.Shirt=o.girl and 144076436 or 144076358 d.Pants=o.girl and 144076512 or 144076760
 for _,p in {"HeadColor","TorsoColor","LeftArmColor","RightArmColor","LeftLegColor","RightLegColor"} do d[p]=C(242,243,243) end
 local m=game:GetService("Players"):CreateHumanoidModelFromDescription(d,Enum.HumanoidRigType.R15)
 m.Name="Boy" m:ScaleTo(o.scale or 1.7)
 local L={}
 for _,j in m:GetDescendants() do if j:IsA("AnimationConstraint") then table.insert(L,{n=j.Name,pa=j.Attachment0.Parent,pb=j.Attachment1.Parent,a=j.Attachment0.CFrame,b=j.Attachment1.CFrame}) end end
 local acc=m:FindFirstChildOfClass("Accessory") local h=acc.Handle local at=h:FindFirstChildOfClass("Attachment") local hl,hr=at.CFrame,m.Head[at.Name].CFrame
 for _,q in m:GetDescendants() do if q:IsA("BasePart") then q.Anchored=true q.CanCollide=false end end
 for _,q in m:GetDescendants() do if q:IsA("Constraint") or q:IsA("WeldConstraint") or q:IsA("JointInstance") or q:IsA("Attachment") or q:IsA("NoCollisionConstraint") or q:IsA("LuaSourceContainer") then q:Destroy() end end
 local r=m.HumanoidRootPart
 r.CFrame=S.cf*CFrame.new(pos)*A(0,180+yaw,0)
 local done={[r]=true}
 for _=1,16 do for _,j in L do if done[j.pa] and not done[j.pb] then j.pb.CFrame=j.pa.CFrame*j.a*(pose[j.n] or CFrame.identity)*j.b:Inverse() done[j.pb]=true end end end
 h.CFrame=m.Head.CFrame*hr*hl:Inverse()
 local low=math.huge
 for _,q in m:GetChildren() do if q:IsA("BasePart") and q~=r then local c,e=q.CFrame,q.Size/2 low=math.min(low,c.Y-math.abs(c.RightVector.Y)*e.X-math.abs(c.UpVector.Y)*e.Y-math.abs(c.LookVector.Y)*e.Z) end end
 local up=V(0,(S.cf*pos).Y-low,0)
 for _,q in m:GetDescendants() do if q:IsA("BasePart") then q.CFrame+=up end end
 m.Head.TextureID="" face(S,m,m.Head,kind)
 if o.girl then local s=m.Head.Size.X
  for i,q in {{0.66,0.95,0.42},{0.92,0.78,0.4},{1.16,0.52,0.34}} do K.oval(S,m,m.Head.CFrame*CFrame.new(0,q[1]*s,0.12*s)*A(8),V(q[2]*s,q[3]*s,q[2]*s),i==2 and C(200,60,30) or C(230,80,35)) end
  h.TextureID="" h.Color=C(215,70,30)
  for _,c in h:GetChildren() do if c:IsA("SurfaceAppearance") then c:Destroy() elseif c:IsA("SpecialMesh") then c.TextureId="" end end end
 m.Humanoid.DisplayDistanceType=Enum.HumanoidDisplayDistanceType.None
 m.Parent=S.f task.wait() task.wait() for _,q in m:GetDescendants() do if q:IsA("NoCollisionConstraint") or q:IsA("Weld") or q:IsA("Animator") or q:IsA("FaceControls") then q:Destroy() end end
 K.line(m,W,W,0.9)
 return m end
function K.gun(S,name,hand,dir,k)
 local rig=Rigs.models[name] local d=rig.pieces.Body
 local hw=S.cf*hand local cf=CFrame.lookAt(hw,hw+S.cf:VectorToWorldSpace(dir))*CFrame.new(-d.joint*k)
 local g=Instance.new("Model") g.Name=name
 for piece,pd in rig.pieces do local p=packs[rig.set]:FindFirstChild(name.."__"..piece,true):Clone() p.Anchored=true p.CanCollide=false p.Color=W p.Material=Enum.Material.SmoothPlastic p.Size=pd.size*k p.CFrame=cf*CFrame.new(pd.center*k) p.Parent=g end
 g.Parent=S.f K.line(g,BLK)
 local c,s=g:GetBoundingBox() local u=S.cf:VectorToWorldSpace(dir.Unit)
 local half=(math.abs(c.RightVector:Dot(u))*s.X+math.abs(c.UpVector:Dot(u))*s.Y+math.abs(c.LookVector:Dot(u))*s.Z)/2
 return S.cf:PointToObjectSpace(c.Position+u*half) end
function K.cam(S,e,t) local a,b=S.cf*e,S.cf*t return string.format("%d: [%.2f, %.2f, %.2f] -> [%.2f, %.2f, %.2f]",S.i,a.X,a.Y,a.Z,b.X,b.Y,b.Z) end
function K.sweep() for _,b in root:GetDescendants() do if b.Name=="Boy" then for _,q in b:GetDescendants() do if q:IsA("Constraint") or q:IsA("NoCollisionConstraint") or q:IsA("Attachment") or q:IsA("JointInstance") or q:IsA("Animator") or q:IsA("WrapTarget") then q:Destroy() end end end end end
return K
