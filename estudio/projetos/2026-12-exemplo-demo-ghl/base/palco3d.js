// motion-design · PALCO 3D: a linguagem "aula com objetos" (estilo 33 do repertório; guia: reference/palco3d.md).
// Fundo de estúdio (claro, tinta, cor da marca ou degradê) + objetos 3D extrudados + título que sobe palavra por palavra na máscara
// + palavra gigante ATRÁS da pessoa. Tudo é função pura de t. A cor vem do marca.css (--m-cor): trocar a cor = mudar UMA linha.
//
// Ordem no HTML (modelo pronto: kit/modelo-palco3d.html):
//   comum.css, marca.css, marca.js, <div id="st"></div>, comum.js, movimento.js, vendor/three.min.js, objeto3d.js, palco3d.js
//
//   const P=PALCO();                                       // PALCO({alfa:true}) = objetos por cima da tela gravada (sai .mov)
//   P.fundos([[0,'claro'],[2.2,'cor'],[5,'tinta'],[7,'festa']]);   // troca SECA, no tempo da palavra · 'festa' = degradê quente; ou a sua lista ['#a','#b','#c']
//   P.poe(P.calendario({mes:'DEZEMBRO',dia:22}),{x:430,y:520,ry:-14, t:.1,de:'cima', sai:3});
//   P.texto({x:860,y:380,sai:3,linhas:[{v:'voz',txt:'agora,',t:.2},{txt:'postar',t:.35},{txt:'automático',t:.5}]});
//   P.texto({camada:'atras',largura:1700,y:60,linhas:[{txt:'Agenda',t:4}],sai:5.3});       // palavra atrás da cabeça
//   P.camera([[0,{s:1}],[4,{s:1.03}]]); P.mergulho(5.3);   // empurrão lento · mergulho na câmera até o corte
//   cena(6,t=>P.quadro(t));
//
// Atores — P.poe(objeto,{x,y (px do palco, centro), s, rx,ry,rz (graus, pose de repouso), t (entra), de, d, sai, para, chaves, faz, som, sombra})
//   de/para: 'esq' 'dir' 'cima' 'baixo' (vem de fora do quadro, girando) · 'camera' (de perto da lente) · 'pop' (selo, ícone pequeno) · 'nada'
//   chaves: [[t,{x,y,s,ry…},'curva'],…] muda a pose no meio da cena (curvas do objeto3d.js)   faz:(t,objeto)=>{} ação própria (girar tambor…)
//   sombra: false tira a sombra de contato (objeto por cima de outro). No modo alfa a sombra é projetada na tela, automática.
// Objetos: icone seta balao pilula interruptor calendario grade cadeado relogio tambor celular video selo cabo placa (cada um documentado abaixo)
// Som: cada entrada e cada corte viram um evento em window.EVENTOS → `gravar.mjs x --html cena.html --eventos som.json` → `som.py som.json som.wav`
// Endereço: ?play assiste em loop · ?cor=%23ff5a1f testa outra cor · ?camada=fundo|frente separa o que fica atrás e na frente da pessoa
(function(){
  const G=Math.PI/180, U=100;                                  // 1 unidade do three = 100 px
  const Q=new URLSearchParams(location.search), raiz=document.documentElement;
  if(Q.get('cor'))raiz.style.setProperty('--m-cor',Q.get('cor'));
  const v=(n,d)=>getComputedStyle(raiz).getPropertyValue('--m-'+n).trim()||d;
  const hex=c=>{const x=c.replace('#','');const y=x.length===3?[...x].map(a=>a+a).join(''):x;return [0,2,4].map(i=>parseInt(y.slice(i,i+2),16));};
  const lum=c=>{const [r,g,b]=hex(c).map(a=>{a/=255;return a<=.03928?a/12.92:Math.pow((a+.055)/1.055,2.4);});return .2126*r+.7152*g+.0722*b;};
  const contraste=(a,b)=>{const [x,y]=[lum(a),lum(b)].sort((m,n)=>n-m);return (x+.05)/(y+.05);};

  function PALCO(o={}){
    const st=$('st'),w=st.offsetWidth,h=st.offsetHeight,T=window.THREE,camada=Q.get('camada');
    const alfa=o.alfa??st.classList.contains('alfa');
    const COR={claro:'#eef1f1',tinta:'#14181b',cor:cor('cor')||'#1557ff',ap1:cor('ap1')||'#e3a21a',ap2:cor('ap2')||'#2280e6',ap3:cor('ap3')||'#25b03a',ap4:cor('ap4')||'#e23b34'};
    const cc=c=>COR[c]||c;                                     // 'cor' 'ap1'… 'claro' 'tinta' ou #hex
    const base=c=>Array.isArray(c)?cc(c[Math.floor(c.length/2)]):cc(c);
    // branco enquanto der leitura (≥ 3:1, letra grande); senão a tinta
    const tintaSobre=c=>contraste(base(c),'#ffffff')>=3?'#f8fafa':COR.tinta;

    // ---------- camadas ----------
    st.insertAdjacentHTML('beforeend',`<style>
      #pk-mundo,#pk-fundo,#pk-atras,#pk-frente{position:absolute;inset:0}#pk-mundo{transform-origin:50% 50%}
      #pk-gl{position:absolute;left:0;top:0;width:${w}px;height:${h}px${alfa?';filter:drop-shadow(0 16px 22px rgba(12,18,30,.30))':''}}
      .pk-t{position:absolute;white-space:nowrap}.pk-l{display:block}.pk-t.centro{text-align:center}
      .pk-m{display:inline-block;overflow:hidden;vertical-align:top;padding:.14em .07em .26em;margin:-.14em -.07em -.26em}
      .pk-m>i{display:inline-block;font-style:inherit;will-change:transform}
      .pk-grito{font-family:var(--m-titulo);font-weight:800;font-stretch:112%;letter-spacing:-.045em;line-height:1.0}
      .pk-voz{font-family:var(--m-serif);font-style:italic;font-weight:400;letter-spacing:-.02em;line-height:1.08}
      </style><div id="pk-mundo"><div id="pk-fundo"></div><div id="pk-atras"></div><canvas id="pk-gl" width="${w}" height="${h}"></canvas><div id="pk-frente"></div></div>`);
    const mundo=$('pk-mundo'),dF=$('pk-fundo'),dA=$('pk-atras'),dT=$('pk-frente'),gl=$('pk-gl');
    if(alfa||camada==='frente'){dF.style.display='none';dA.style.display='none';st.style.background='transparent';}
    if(camada==='fundo'){gl.style.display='none';dT.style.display='none';}
    const fov=24,O=OBJETO3D(gl,{w,h,fov,tom:'neutro',exposicao:1.0,luzChave:1.55,corEstudio:0xb9bdc2});
    O.renderer.toneMapping=T.NoToneMapping;   // a cor da marca sai na tela como está no marca.css (o mapeamento de tom puxava o azul para o roxo)
    O.camera.far=200;O.poeCamera({az:0,el:0,dist:h/U/2/Math.tan(fov/2*G)});
    O.luz.position.set(-4,7,9);O.cena.environmentIntensity=.3;/* luz calibrada pelo pixel: frente do objeto = cor do marca.css (#1557ff sai #2157f7); subiu a luz, meça de novo */O.cena.add(new T.AmbientLight(0xffffff,1.4));
    const X=x=>(x-w/2)/U,Y=y=>(h/2-y)/U;

    // ---------- materiais e geometria ----------
    const mat=(c,p={})=>new T.MeshPhysicalMaterial(Object.assign({color:cc(c),roughness:.5,metalness:0,clearcoat:.05,clearcoatRoughness:.35,specularIntensity:.3},p));
    const metal=()=>mat('#a9afb6',{metalness:1,roughness:.24,envMap:O.cena.environment,envMapIntensity:1});
    const grp=(...f)=>{const g=new T.Group();f.forEach(x=>g.add(x));return g;};
    const PINTAR=[];                                           // texturas com letra: repintadas quando a fonte chega
    // rosto(larg, alt, desenha(ctx,w,h)) em px → textura (2×)
    function rosto(lw,lh,fn){const c=document.createElement('canvas'),k=2;c.width=Math.ceil(lw*k);c.height=Math.ceil(lh*k);const x=c.getContext('2d'),tx=new T.CanvasTexture(c);
      tx.colorSpace=T.SRGBColorSpace;tx.anisotropy=8;const pinta=()=>{x.setTransform(k,0,0,k,0,0);x.clearRect(0,0,lw,lh);x.fontStretch='expanded';fn(x,lw,lh);tx.needsUpdate=true;};PINTAR.push(pinta);pinta();return tx;}
    const enche=(x,c,lw,lh)=>{if(Array.isArray(c)){const g=x.createLinearGradient(0,lh,lw,0);c.forEach((k,i)=>g.addColorStop(i/(c.length-1),cc(k)));x.fillStyle=g;}else x.fillStyle=cc(c);x.fillRect(0,0,lw,lh);};
    const fonte=(px,peso=800)=>`${peso} ${px}px ${v('titulo','Archivo')}`;
    // escreve encaixando na largura (nunca corta a palavra)
    function escreve(x,s,cx,cy,px,larg,c,alin='center',peso=800){x.textAlign=alin;x.textBaseline='middle';x.fillStyle=c;x.letterSpacing=(-px*.035)+'px';x.font=fonte(px,peso);const m=x.measureText(s).width;if(m>larg){px*=larg/m;x.letterSpacing=(-px*.035)+'px';x.font=fonte(px,peso);}x.fillText(s,cx,cy);}
    function desIcone(x,n,cx,cy,tam,c,esp=2.4){x.save();x.translate(cx-tam/2,cy-tam/2);x.scale(tam/24,tam/24);x.strokeStyle=c;x.fillStyle=c;x.lineWidth=esp;x.lineCap=x.lineJoin='round';
      const d=new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg">${ICON[n]||''}</svg>`,'image/svg+xml');
      d.querySelectorAll('path,circle,rect').forEach(e=>{const a=k=>+e.getAttribute(k)||0;let q;if(e.tagName==='path')q=new Path2D(e.getAttribute('d'));else{q=new Path2D();if(e.tagName==='circle')q.arc(a('cx'),a('cy'),a('r'),0,7);else q.roundRect(a('x'),a('y'),a('width'),a('height'),a('rx'));}x.stroke(q);if(CHEIO.has(n))x.fill(q);});x.restore();}
    const CHEIO=new Set(['play','bolt','star','heart']);
    function forma(lw,lh,r){const s=new T.Shape(),a=lw/2,b=lh/2;r=Math.min(r,a,b);s.moveTo(-a+r,-b);s.lineTo(a-r,-b);s.absarc(a-r,-b+r,r,-Math.PI/2,0);s.lineTo(a,b-r);s.absarc(a-r,b-r,r,0,Math.PI/2);s.lineTo(-a+r,b);s.absarc(-a+r,b-r,r,Math.PI/2,Math.PI);s.lineTo(-a,-b+r);s.absarc(-a+r,-b+r,r,Math.PI,Math.PI*1.5);return s;}
    // extruda uma forma (px/100) com chanfro macio; UV = posição na caixa lw×lh; frente em z = +prof/2
    function extruda(sh,lw,lh,prof,ch){ch=Math.min(ch,prof*.45);const g=new T.ExtrudeGeometry(sh,{depth:prof-2*ch,bevelEnabled:true,bevelThickness:ch,bevelSize:ch,bevelOffset:-ch,bevelSegments:5,curveSegments:14});
      g.translate(0,0,ch-prof/2);const p=g.attributes.position,u=g.attributes.uv;for(let i=0;i<p.count;i++)u.setXY(i,p.getX(i)/lw+.5,p.getY(i)/lh+.5);return g;}
    const malha=(g,m)=>new T.Mesh(g,m);
    // placa({w,h,r,prof,cor,desenha}) — a peça-base: retângulo arredondado grosso. cor '#hex', nome ou [degradê]; desenha(ctx,w,h) pinta a frente
    function placa({w:lw=300,h:lh=200,r=40,prof=36,cor='claro',lado,desenha,brilho}={}){
      const g=extruda(forma(lw/U,lh/U,r/U),lw/U,lh/U,prof/U,Math.min(prof*.22,9)/U),tem=desenha||Array.isArray(cor);
      const map=tem?rosto(lw,lh,(x,a,b)=>{enche(x,cor,a,b);desenha&&desenha(x,a,b);}):null;
      const lat=lado==='mapa'?mat('#ffffff',{map}):Array.isArray(cor)&&!lado?mat('#ffffff',{map:rosto(lw,lh,(x,a,b)=>enche(x,cor,a,b))}):mat(lado||base(cor));
      const m=malha(g,[tem?mat('#ffffff',{map,...brilho}):mat(cor,brilho),lat]);const q=grp(m);q.userData={w:lw,h:lh};return q;}
    // glifo em relevo a partir do ICON do comum.js (traço vira tubo; ícone cheio vira extrusão). tam em px
    function relevo(n,tam,c,esp=2.6){
      const g=new T.Group(),m=mat(c),k=tam/24/U,pr=new T.SVGLoader().parse(`<svg xmlns="http://www.w3.org/2000/svg">${ICON[n]||''}</svg>`),P3=q=>new T.Vector3((q.x-12)*k,(12-q.y)*k,0);
      const esf=new T.SphereGeometry(esp/2*k,14,10);
      pr.paths.forEach(pt=>{
        if(CHEIO.has(n)){pt.toShapes().forEach(s=>{const f=new T.Shape(s.getPoints(10).map(q=>{const z=P3(q);return new T.Vector2(z.x,z.y);}));g.add(malha(extruda(f,1,1,esp*2.2*k,esp*.4*k),m));});return;}
        pt.subPaths.forEach(sp=>{const L=[];sp.getPoints(9).map(P3).forEach(q=>{if(!L.length||q.distanceTo(L[L.length-1])>1e-4)L.push(q);});
          if(sp.autoClose&&L.length>2)L.push(L[0].clone());
          L.forEach((q,i)=>{const e=malha(esf,m);e.position.copy(q);g.add(e);if(!i)return;const a=L[i-1],d=q.clone().sub(a),cil=malha(new T.CylinderGeometry(esp/2*k,esp/2*k,d.length(),14,1,true),m);cil.position.copy(a).addScaledVector(d,.5);cil.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),d.normalize());g.add(cil);});});});
      return g;}

    // ---------- objetos (todos centrados; medidas em px) ----------
    const B={placa,relevo,
      // app/ideia: icone({ico:'chat',cor:'cor'|['#a','#b'],tam:300,tinta})  ico = nome do ICON do comum.js · logo próprio: desenha(ctx,w,h)
      icone({ico,cor='cor',tam=300,tinta,desenha,esp}={}){const g=placa({w:tam,h:tam,r:tam*.25,prof:tam*.2,cor,desenha});if(ico){const r=relevo(ico,tam*.6,tinta||tintaSobre(cor),esp);r.position.z=tam*.1/U;g.add(r);}return g;},
      // crescimento: seta({cor:'ap3',h:320,w:170})
      seta({cor='ap3',h:lh=320,w:lw=170}={}){const a=lw/2/U,b=lh/2/U,c=a*.5,k=a*1.05,s=new T.Shape([[-c,-b],[c,-b],[c,b-k],[a,b-k],[0,b],[-a,b-k],[-c,b-k]].map(q=>new T.Vector2(...q)));const g=grp(malha(extruda(s,1,1,lw*.34/U,lw*.03/U),mat(cor)));g.userData={w:lw,h:lh};return g;},
      // conversa: balao({texto,sub,cor,w,h,rabo:'esq'|'dir',pontos:true,ico})
      balao({texto,sub,cor='claro',w:lw=620,h:lh=130,rabo='esq',pontos,ico}={}){
        if(pontos){lw=lw===620?250:lw;lh=lh===130?150:lh;}
        const tt=tintaSobre(cor),g=placa({w:lw,h:lh,r:Math.min(lh*.38,56),prof:36,cor,desenha:(x,a,b)=>{
          if(pontos){x.fillStyle=cc('cor')===base(cor)?tt:cc('cor');[-1,0,1].forEach(i=>{x.beginPath();x.arc(a/2+i*a*.18,b/2,b*.085,0,7);x.fill();});return;}
          const e=ico?b*.95:b*.36;if(ico){x.fillStyle=tt+'22';x.beginPath();x.arc(b*.5,b/2,b*.3,0,7);x.fill();desIcone(x,ico,b*.5,b/2,b*.34,tt);}
          if(sub){x.globalAlpha=.72;escreve(x,sub,e,b*.32,b*.2,a-e-b*.3,tt,'left',600);x.globalAlpha=1;}
          escreve(x,texto||'',e,sub?b*.62:b*.53,b*(sub?.32:.38),a-e-b*.3,tt,'left');}});
        const d=rabo==='dir'?-1:1,s=new T.Shape([[0,0],[.52,0],[-.06,-.42]].map(q=>new T.Vector2(q[0]*d,q[1]))),r=malha(extruda(s,1,1,.28,.03),mat(Array.isArray(cor)?cor[d>0?0:cor.length-1]:cor));
        r.position.set(-d*(lw/2-46)/U,(-lh/2+8)/U,0);g.add(r);return g;},
      // rótulo, notificação, estado: pilula({texto,sub,ico,cor,w,h}) — sem w, a largura sai do texto
      pilula({texto='',sub,ico,cor='claro',corIco,w:lw,h:lh=110}={}){const tt=tintaSobre(cor),e=ico?lh*1.02:lh*.38;
        if(!lw){const x=document.createElement('canvas').getContext('2d');const m=(s,q)=>{x.font=fonte(lh*q);x.fontStretch='expanded';return x.measureText(s||'').width;};lw=Math.ceil(e+Math.max(m(texto,sub?.31:.4),m(sub,.21))*1.06+lh*.42);}
        const g=placa({w:lw,h:lh,r:lh*.27,prof:lh*.24,cor,desenha:(x,a,b)=>{
          if(ico&&!corIco)desIcone(x,ico,b*.55,b/2,b*.44,tt,2.8);
          escreve(x,texto,e,sub?b*.36:b*.53,b*(sub?.31:.4),a-e-b*.3,tt,'left');if(sub){x.globalAlpha=.66;escreve(x,sub,e,b*.69,b*.21,a-e-b*.3,tt,'left',600);}x.globalAlpha=1;}});
        if(ico&&corIco){const s=B.icone({ico,cor:corIco,tam:lh*.62});s.position.set((-lw/2+lh*.55)/U,0,lh*.14/U);g.add(s);}return g;},
      // liga/desliga: o=P.interruptor({texto}); faz:t=>o.liga(k 0..1)
      interruptor({texto='',w:lw=420,h:lh=110}={}){const g=B.pilula({texto,w:lw,h:lh}),tw=lh*.92,th=lh*.5,m0=mat('#c3c9cf'),tr=malha(extruda(forma(tw/U,th/U,th/2/U),1,1,.12,.03),m0),b=malha(new T.CylinderGeometry(th*.4/U,th*.4/U,.16,40),mat('#ffffff'));
        b.rotation.x=Math.PI/2;const cx=lw/2-lh*.3-tw/2;tr.position.set(cx/U,0,lh*.12/U);b.position.set(0,0,(lh*.12+9)/U);g.add(tr,b);const c0=new T.Color('#c3c9cf'),c1=new T.Color(cc('ap3'));
        g.liga=k=>{b.position.x=(cx+(k-.5)*(tw-th))/U;m0.color.copy(c0).lerp(c1,C(k));};g.liga(0);return g;},
      // data: calendario({mes,dia,cor:'ap4',tam:560})
      calendario({mes='JANEIRO',dia=1,cor='ap4',tam=560}={}){const g=placa({w:tam,h:tam*1.02,r:tam*.09,prof:tam*.13,cor:'claro',lado:'mapa',desenha:(x,a,b)=>{x.fillStyle=cc(cor);x.fillRect(0,0,a,b*.25);escreve(x,mes,a/2,b*.145,b*.1,a*.8,tintaSobre(cor));escreve(x,String(dia),a/2,b*.63,b*.46,a*.8,COR.tinta);}});
        [-.27,.27].forEach(k=>{const a=malha(new T.TorusGeometry(tam*.062/U,tam*.016/U,14,40),metal());a.rotation.y=Math.PI/2;a.scale.y=1.25;a.position.set(k*tam/U,tam*.51/U,0);g.add(a);});g.userData={w:tam,h:tam*1.02};return g;},
      // mês inteiro virando: g=P.grade({col:7,lin:5}); faz:t=>g.enche(k 0..1) — as teclas viram em onda, de branco+número para cor+ícone
      grade({col=7,lin=5,cel=130,vao=12,cores=['cor','ap4','ap2','ap1','ap3'],icos=['play','cal','chat','star']}={}){const g=new T.Group(),L=[];
        for(let i=0;i<col*lin;i++){const c=cores[(i*3+Math.floor(i/col))%cores.length],n=i+1,k=placa({w:cel,h:cel*.86,r:cel*.17,prof:cel*.2,cor:'claro',desenha:(x,a,b)=>escreve(x,n>31?'':String(n),a*.17,b*.24,b*.2,a,COR.tinta+'aa','left')}),
          q=placa({w:cel,h:cel*.86,r:cel*.17,prof:cel*.2,cor:c,desenha:(x,a,b)=>desIcone(x,icos[(i+Math.floor(i/col))%icos.length],a/2,b/2,b*.42,tintaSobre(c))}),t=grp(k,q);
          t.position.set(((i%col)-(col-1)/2)*(cel+vao)/U,((lin-1)/2-Math.floor(i/col))*(cel*.86+vao)/U,0);g.add(t);L.push([t,k,q]);}
        g.enche=k=>L.forEach(([t,a,b],i)=>{const u=eio(p(k*(1+.22),i/L.length,i/L.length+.22));t.rotation.x=u<.5?-u*Math.PI:(1-u)*Math.PI;t.position.z=Math.sin(Math.PI*u)*.5;a.visible=u<.5;b.visible=u>=.5;});g.enche(0);
        g.userData={w:col*(cel+vao),h:lin*(cel*.86+vao)};return g;},
      // segurança: c=P.cadeado({cor,tam}); c.abre(k)
      cadeado({cor='cor',tam=420}={}){const g=new T.Group(),lw=tam*.86,lh=tam*.72,c=placa({w:lw,h:lh,r:tam*.13,prof:tam*.3,cor}),f=mat('#12161a',{roughness:.7}),ar=new T.Group(),m=metal(),R=tam*.25/U,e=tam*.055/U,q=malha(new T.TorusGeometry(R,e,20,60,Math.PI),m);
        c.position.y=-tam*.2/U;[-1,1].forEach(s=>{const z=malha(new T.CylinderGeometry(e,e,tam*.3/U,24),m);z.position.set(s*R,-tam*.15/U,0);ar.add(z);});ar.add(q);ar.position.y=tam*.33/U;
        const b=malha(new T.CylinderGeometry(tam*.055/U,tam*.055/U,.05,32),f);b.rotation.x=Math.PI/2;b.position.set(0,-tam*.16/U,tam*.15/U);const d=malha(new T.BoxGeometry(tam*.05/U,tam*.15/U,.05),f);d.position.set(0,-tam*.24/U,tam*.15/U);
        g.add(ar,c,b,d);g.abre=k=>{ar.position.y=(tam*.33+tam*.12*k)/U;ar.rotation.y=k*.5;};g.userData={w:lw,h:tam*1.15};return g;},
      // espera: r=P.relogio({cor,tam}); faz:t=>r.hora(3,20)
      relogio({cor='cor',tam=360}={}){const g=new T.Group(),R=tam/2/U,aro=malha(new T.TorusGeometry(R*.93,R*.085,24,90),mat(cor)),f=malha(new T.CylinderGeometry(R*.93,R*.93,R*.12,80),[mat('claro'),mat('#ffffff',{map:rosto(400,400,(x)=>{x.fillStyle='#eef1f1';x.fillRect(0,0,400,400);x.strokeStyle=COR.tinta;x.lineCap='round';for(let i=0;i<12;i++){x.lineWidth=i%3?5:9;const a=i*Math.PI/6;x.beginPath();x.moveTo(200+Math.sin(a)*(i%3?160:150),200-Math.cos(a)*(i%3?160:150));x.lineTo(200+Math.sin(a)*174,200-Math.cos(a)*174);x.stroke();}})}),mat('claro')]);
        f.rotation.set(Math.PI/2,Math.PI/2,0,'XYZ');const pt=(l,e,c,z)=>{const k=new T.Group(),m=malha(extruda(forma(e*R,l*R,e*R/2),1,1,.06,.02),mat(c));m.position.y=l*R*.42;k.add(m);k.position.z=z;g.add(k);return k;};
        g.add(f,aro);const hh=pt(.5,.09,'#14181b',R*.1),mm=pt(.72,.06,'ap4',R*.15),c=malha(new T.CylinderGeometry(R*.075,R*.075,.1,30),mat('#14181b'));c.rotation.x=Math.PI/2;c.position.z=R*.2;g.add(c);
        g.hora=(a,b)=>{hh.rotation.z=-(a+b/60)*30*G;mm.rotation.z=-b*6*G;};g.hora(3,0);g.userData={w:tam,h:tam};return g;},
      // variações de UMA coisa: d=P.tambor({faces:[{texto,cor},…],w,h}); faz:t=>d.mostra(i) (i pode ser quebrado = girando)
      tambor({faces,w:lw=520,h:lh=130}={}){const g=new T.Group(),e=new T.Group(),n=Math.max(6,faces.length),ap=lh/2/Math.tan(Math.PI/n);
        for(let i=0;i<n;i++){const f=faces[i%faces.length],a=i*2*Math.PI/n,c=f.cor||['claro','cor','ap2','ap1'][i%4],k=placa({w:lw,h:lh*.985,r:14,prof:26,cor:c,desenha:(x,A,b)=>escreve(x,f.texto,A/2,b*.54,b*.52,A*.88,tintaSobre(c))});k.position.set(0,Math.sin(a)*(ap-13)/U,Math.cos(a)*(ap-13)/U);k.rotation.x=-a;e.add(k);}
        const nu=malha(new T.CylinderGeometry(ap*.8/U,ap*.8/U,(lw+34)/U,48),metal());nu.rotation.z=Math.PI/2;e.add(nu);const inc=new T.Group();inc.rotation.x=.2;inc.add(e);g.add(inc);g.mostra=i=>{e.rotation.x=i*2*Math.PI/n;};g.userData={w:lw,h:ap*2.2};return g;},
      // aparelho: celular({desenha(ctx,w,h),h:760}) — tela desenhada por você em px (360×760 por padrão)
      celular({h:lh=760,desenha,cor='#0e1114'}={}){const lw=lh*.49,g=placa({w:lw,h:lh,r:lh*.075,prof:lh*.045,cor}),tw=lw*.91,th=lh*.955,t=malha(new T.ShapeGeometry(forma(tw/U,th/U,lh*.06/U),16),mat('#ffffff',{map:rosto(tw,th,(x,a,b)=>{enche(x,'claro',a,b);desenha&&desenha(x,a,b);x.fillStyle='#0e1114';x.beginPath();x.roundRect(a*.36,b*.018,a*.28,b*.03,99);x.fill();}),roughness:.25}));
        const pp=t.geometry.attributes.position,u=t.geometry.attributes.uv;for(let i=0;i<pp.count;i++)u.setXY(i,pp.getX(i)/(tw/U)+.5,pp.getY(i)/(th/U)+.5);t.position.z=(lh*.0225+1)/U;g.add(t);return g;},
      // aula/vídeo: video({titulo,cor:['#a','#b'],w})
      video({titulo='',cor='ap4',w:lw=560,h:lh}={}){lh=lh||lw*.58;return placa({w:lw,h:lh,r:lw*.055,prof:lw*.05,cor,desenha:(x,a,b)=>{const q=tintaSobre(cor);x.fillStyle='#f8fafa';x.beginPath();x.arc(a/2,b*.42,b*.15,0,7);x.fill();desIcone(x,'play',a/2+b*.012,b*.42,b*.15,COR.tinta);if(titulo)escreve(x,titulo,a*.07,b*.8,b*.105,a*.84,q,'left');x.globalAlpha=.4;x.fillStyle=q;x.fillRect(a*.07,b*.9,a*.86,b*.018);x.globalAlpha=1;x.fillRect(a*.07,b*.9,a*.3,b*.018);}});},
      // confirmação: selo({ico:'check',cor:'ap3',tam:120})
      selo({ico='check',cor='ap3',tam=120}={}){const g=new T.Group(),c=malha(new T.CylinderGeometry(tam/2/U,tam/2/U,tam*.2/U,64),mat(cor));c.rotation.x=Math.PI/2;const r=relevo(ico,tam*.58,'#ffffff',3.2);r.position.z=tam*.1/U;g.add(c,r);g.userData={w:tam,h:tam};return g;},
    };
    // ligação entre dois pontos do palco: c=P.cabo({de:[x,y],ate:[x,y],arco:-140,cor,t,sai,acende:segundo em que a cor corre por ele}); c.liga(k) acende na mão; c.ponto(k) → [x,y] para levar um objeto pelo cabo
    B.cabo=function({de,ate,arco=-120,cor='cor',esp=14,t=0,sai=1e9,acende}={}){const c=new T.QuadraticBezierCurve3(new T.Vector3(X(de[0]),Y(de[1]),0),new T.Vector3(X((de[0]+ate[0])/2),Y((de[1]+ate[1])/2+arco*2),.6),new T.Vector3(X(ate[0]),Y(ate[1]),0)),N=120,g=new T.TubeGeometry(c,N,esp/2/U,16),a=malha(g,mat('#4a5158',{metalness:.7,roughness:.35})),g2=new T.TubeGeometry(c,N,esp*.62/U,16),b=malha(g2,mat(cor)),q=grp(a,b);
      [[0,1],[1,-1]].forEach(([k,d])=>{const m=malha(new T.CylinderGeometry(esp*1.25/U,esp*1.25/U,esp*3/U,32),metal()),tg=c.getTangent(k);m.position.copy(c.getPoint(k)).addScaledVector(tg,d*esp/U);m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),tg);q.add(m);});
      q.liga=k=>{b.visible=k>.001;g2.setDrawRange(0,Math.floor(C(k)*N)*16*6);};q.ponto=k=>{const z=c.getPoint(C(k));return [z.x*U+w/2,h/2-z.y*U];};q.liga(0);O.cena.add(q);FIXOS.push([q,t,sai,acende]);if(acende!=null)som(acende+.25,'vento',.16);return q;};

    // ---------- atores ----------
    const ATORES=[],FIXOS=[],EV=[];
    const sombraTx=(()=>{const c=document.createElement('canvas');c.width=c.height=256;const x=c.getContext('2d'),g=x.createRadialGradient(128,128,0,128,128,128);g.addColorStop(0,'rgba(8,12,18,.55)');g.addColorStop(.45,'rgba(8,12,18,.26)');g.addColorStop(1,'rgba(8,12,18,0)');x.fillStyle=g;x.fillRect(0,0,256,256);return new T.CanvasTexture(c);})();
    const som=(t,tipo,g,pan=0,extra={})=>EV.push({t:+t.toFixed(3),tipo,g,pan:+pan.toFixed(2),...extra});
    function poe(obj,a={}){const A=Object.assign({x:w/2,y:h/2,s:1,rx:4,ry:-14,rz:0,t:0,de:'baixo',d:.42,sai:1e9,para:null,ds:.24,deriva:1},a);A.obj=obj;A.g=new T.Group();A.g.add(obj);A.g.rotation.order='YXZ';A.i=ATORES.length;O.cena.add(A.g);
      const u=obj.userData||{};A.w=(u.w||300);A.h=(u.h||300);
      if(!alfa&&A.sombra!==false){A.sb=malha(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({map:sombraTx,transparent:true,depthWrite:false,toneMapped:false}));A.sb.renderOrder=-1;O.cena.add(A.sb);}
      if(A.som!==false&&A.de!=='nada')A.de==='pop'?som(A.t+.05,'pop',A.som||.16,(A.x/w-.5)*.6):som(A.t+.05,'vento',A.som||.2,(A.x/w-.5)*.6);
      ATORES.push(A);return obj;}
    const FORA={esq:[-1,0],dir:[1,0],cima:[0,-1],baixo:[0,1]};
    // deslocamento e giro para uma direção; k = 0 no lugar, 1 fora do quadro
    function fora(A,dir,k,P0){const f=FORA[dir];if(!f)return;const m=Math.max(A.w,A.h)*A.s*.75+60;P0.x+=f[0]*k*(f[0]<0?P0.x+m:w-P0.x+m);P0.y+=f[1]*k*(f[1]<0?P0.y+m:h-P0.y+m);P0.ry+=(f[0]||.5)*58*k;P0.rx+=f[1]*-34*k;P0.rz+=(f[0]-f[1]*.4)*-14*k;}
    // quem está saindo quando o palco troca some no corte (nada sobra por um quadro no palco novo)
    const ate=(sai,ds)=>{const c=(F||[]).find(([c],i)=>i&&c>=sai-1e-4&&c<sai+ds);return c?c[0]:sai+ds;};
    function posa(A,t){const vis=t>=A.t&&t<ate(A.sai,A.ds);A.g.visible=vis;if(A.sb)A.sb.visible=vis;if(!vis)return;
      const q={x:A.x,y:A.y,s:A.s,rx:A.rx,ry:A.ry,rz:A.rz};if(A.chaves)Object.assign(q,O.chaves(t,[[A.t,{...q}],...A.chaves]));
      const e=expoOut(p(t,A.t,A.t+A.d)),z=p3in(p(t,A.sai,A.sai+A.ds)),ds=A.i*1.7,D=A.deriva*e;
      q.ry+=Math.sin(t*.9+ds)*2.6*D;q.rx+=Math.sin(t*.7+ds*2)*1.4*D;q.y+=Math.sin(t*1.15+ds)*4*D;
      let esc=q.s;if(A.de==='camera'){esc*=1+1.6*(1-e);q.ry+=40*(1-e);}else if(A.de==='pop')esc*=.35+.65*back(p(t,A.t,A.t+.28),1.9);else fora(A,A.de,1-e,q);
      if(z>0){const para=A.para||(A.de in FORA?A.de:'baixo');if(para==='camera')esc*=1+2.4*z;else if(para==='pop')esc*=1-.999*z;else fora(A,para,z,q);}
      A.g.position.set(X(q.x),Y(q.y),(A.z||0)/U);A.g.rotation.set(q.rx*G,q.ry*G,q.rz*G);A.g.scale.setScalar(esc);
      if(A.sb){const y=(A.chaves?q.y:A.y)+A.h*q.s/2+34,L=Math.max(0,1-Math.abs(q.y-(A.chaves?q.y:A.y))/(A.h*.9));A.sb.position.set(X(q.x),Y(y),-1.2);A.sb.scale.set(A.w*q.s*1.25/U,Math.min(A.w,420)*q.s*.13/U,1);A.sb.material.opacity=L;}
      if(A.faz)A.faz(t,A.obj);}

    // ---------- texto ----------
    const TX=[];let F=[[0,'claro']];
    const fundoEm=t=>F.reduce((a,f)=>t>=f[0]?f:a,F[0])[1];
    const css=c=>{if(c==='claro')return 'radial-gradient(85% 95% at 46% 40%,#f1f4f3 0%,#e6eae9 55%,#d6dadc 100%)';if(c==='tinta')return 'radial-gradient(80% 90% at 50% 38%,#1c2226 0%,#12171a 52%,#0a0d0f 100%)';
      if(Array.isArray(c))return `linear-gradient(62deg,${c.map(cc).join(',')})`;const b=cc(c);return `radial-gradient(85% 95% at 42% 38%,${mix(b,'#ffffff',.13)} 0%,${b} 50%,${mix(b,'#000000',.26)} 100%)`;};
    // texto({x,y,alin:'centro',camada:'atras',largura,cor,tam,sai,linhas:[{txt,v:'voz',t:0|[t por palavra],tam,cor}]})
    function texto(a){const el=document.createElement('div');el.className='pk-t'+(a.alin==='centro'||a.largura?' centro':'');(a.camada==='atras'?dA:dT).appendChild(el);const W_=[];let t0=1e9;
      a.linhas.forEach(l=>{const d=document.createElement('span');d.className='pk-l '+(l.v==='voz'?'pk-voz':'pk-grito');d.style.fontSize=(l.tam||a.tam||(l.v==='voz'?118:128))+'px';const c=l.cor||a.cor;if(c)d.style.color=cc(c);
        l.txt.split(' ').forEach((s,i)=>{if(i)d.append(' ');const m=document.createElement('span');m.className='pk-m';const n=document.createElement('i');n.textContent=s;m.append(n);d.append(m);const tt=Array.isArray(l.t)?l.t[Math.min(i,l.t.length-1)]:(l.t||0)+i*.07;t0=Math.min(t0,tt);W_.push([n,tt]);});el.append(d);});
      const o={a,el,W:W_,t0,auto:!a.cor};TX.push(o);return el;}
    function assenta(o){const {a,el}=o;if(o.auto){const c=fundoEm(o.t0+.001);el.style.color=c==='claro'?COR.tinta:tintaSobre(c);}
      if(a.largura){const l=el.firstChild;l.style.fontSize='100px';el.style.transform='none';const m=l.offsetWidth||el.offsetWidth;l.style.fontSize=Math.min(100*a.largura/m,h*(a.maxAlt||.36))+'px';}
      el.style.left=(a.x??w/2)+'px';el.style.top=(a.y||0)+'px';el.style.transform=el.classList.contains('centro')?'translateX(-50%)':'';}
    function anda(o,t){const s=o.a.sai??1e9,on=t>=o.t0&&t<ate(s,.26);o.el.style.visibility=on?'visible':'hidden';if(!on)return;
      o.W.forEach(([n,a],i)=>{const e=expoOut(p(t,a,a+.42)),z=p3in(p(t,s+i*.012,s+.2+i*.012));n.style.transform=`translateY(${(135*(1-e)-135*z).toFixed(2)}%)`;});}

    // ---------- câmera e corte ----------
    let KC=null;const MERG=[];
    const P={w,h,O,COR,ev:EV,mat,metal,rosto,escreve,desIcone,tintaSobre,som,poe,texto,...B,
      fundos(L){L=L.map(([t,c,...r])=>[t,c==='festa'?['#f0a23a','#e5403b','#b3202c']:c,...r]);F=L;L.forEach(([t],i)=>{if(i)som(t,'vento',.3,0,{dur:.42});});},
      camera(K){KC=K;},
      mergulho(t){MERG.push(t);som(t,'vento',.42,0,{dur:.6,f1:1400});},
      quadro(t){P.t=t;const f=fundoEm(t);if(P._f!==f){P._f=f;dF.style.background=css(f);}
        ATORES.forEach(A=>posa(A,t));FIXOS.forEach(([q,a,b,l])=>{q.visible=t>=a&&t<b;if(l!=null)q.liga(eio(p(t,l,l+.6)));});TX.forEach(o=>anda(o,t));
        const c=KC?O.chaves(t,KC):{s:1};let s=c.s||1;MERG.forEach(m=>{if(t<m)s*=1+1.5*p3in(p(t,m-.22,m));});
        mundo.style.transform=`translate(${(c.x||0).toFixed(1)}px,${(c.y||0).toFixed(1)}px) scale(${s.toFixed(4)})`;
        O.render();},
    };
    // eventos a < 0,09 s viram um só (o mais forte): dez objetos juntos = um som
    Object.defineProperty(window,'EVENTOS',{configurable:true,get(){const L=[];[...EV].sort((a,b)=>a.t-b.t).forEach(e=>{const u=L[L.length-1];if(u&&e.t-u.t<.09){if(e.g>u.g)L[L.length-1]=e;}else L.push(e);});return {dur:window.DUR,semente:1,pico:-1,eventos:L};}});
    // há movimento rápido em t? (o gravar.mjs só gasta subquadros de desfoque aí; deriva lenta não precisa). Ator com faz conta sempre, a não ser que declare mexe:[[ini,fim],…]
    window.MEXE=t=>{const d=(a,b)=>t>=a-.05&&t<=b+.05;return ATORES.some(A=>d(A.t,A.t+A.d+.1)||d(A.sai,A.sai+A.ds)||(A.chaves&&A.chaves.some(([c],i)=>d(i?A.chaves[i-1][0]:A.t,c)))||(A.faz&&(A.mexe?A.mexe.some(([a,b])=>d(a,b)):t>=A.t&&t<A.sai+A.ds)))
      ||TX.some(o=>{const u=o.W[o.W.length-1][1],s=o.a.sai??1e9;return d(o.t0,u+.45)||d(s,s+.3);})||FIXOS.some(f=>f[3]!=null&&d(f[3],f[3]+.6))||MERG.some(m=>d(m-.25,m));};
    const pronta=()=>{PINTAR.forEach(f=>f());TX.forEach(assenta);if(P.t!=null)P.quadro(P.t);};
    queueMicrotask(()=>TX.forEach(assenta));
    Promise.all([document.fonts.load(fonte(80),'Aç'),document.fonts.load(fonte(80,600),'Aç'),document.fonts.load(`italic 400 80px ${v('serif','Instrument Serif')}`,'Aç')]).then(pronta);
    return P;
  }
  window.PALCO=PALCO;
})();
