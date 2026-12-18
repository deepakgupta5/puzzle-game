function drawPuzzle(canvas, entries, poses, colors, angle){
  const ctx=canvas.getContext('2d');
  const theta = angle*Math.PI/180, c=Math.cos(theta), s=Math.sin(theta);
  const project=([x,y,z])=>[x*c-y*s,(x*s+y*c)*0.5-z*0.866,(x*s+y*c)*0.866+z*0.5];
  const faces=[];
  entries.forEach(([name,cells],index)=>{
    if(!poses.has(name))return;
    const offset=poses.get(name);
    for(const cell of cells){
      const base=cell.map((x,i)=>x+offset[i]);
      for(const [dim,normal] of [[0,s],[1,c],[2,1]]){
        if(Math.abs(normal)<1e-8)continue;
        const u=(dim+1)%3,v=(dim+2)%3;
        const points=[[0,0],[1,0],[1,1],[0,1]].map(([a,b])=>{
          const p=base.slice();p[dim]+=normal>0?1:0;p[u]+=a;p[v]+=b;return project(p);
        });
        faces.push({points,depth:points.reduce((n,p)=>n+p[2],0)/4,index,dim});
      }
    }
  });
  ctx.clearRect(0,0,canvas.width,canvas.height);
  if(!faces.length)return;
  const bounds=[Infinity,Infinity,-Infinity,-Infinity];
  for(const face of faces)for(const [x,y] of face.points){
    bounds[0]=Math.min(bounds[0],x);bounds[1]=Math.min(bounds[1],y);
    bounds[2]=Math.max(bounds[2],x);bounds[3]=Math.max(bounds[3],y);
  }
  const scale=Math.min(770/(bounds[2]-bounds[0]||1),430/(bounds[3]-bounds[1]||1));
  for(const face of faces.sort((a,b)=>a.depth-b.depth)){
    ctx.beginPath();
    face.points.forEach(([x,y],i)=>{
      const px=430+(x-(bounds[0]+bounds[2])/2)*scale, py=250+(y-(bounds[1]+bounds[3])/2)*scale;
      if(i)ctx.lineTo(px,py);else ctx.moveTo(px,py);
    });
    ctx.closePath();ctx.fillStyle=colors[face.index%colors.length];ctx.fill();
    ctx.fillStyle=['#0002','#0004','#fff1'][face.dim];ctx.fill();
    ctx.strokeStyle='#20283255';ctx.stroke();
  }
}
