// Blender에서 내보낸 room.glb 를 웹용으로 줄인다: 법선 버리기(구운 조명이라 필요 없음), 정점 합치기,
// 눈에 안 띄는 만큼 삼각형 줄이기(서브디비전한 베개·이불 등, 약 24만 → 4.4만), 양자화, meshopt 압축.
// 실행: node pack-glb.mjs <in.glb> <out.glb>
import { NodeIO } from '@gltf-transform/core';
import { EXTMeshoptCompression, KHRMeshQuantization } from '@gltf-transform/extensions';
import { weld, quantize, reorder, prune, dedup, simplify } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptSimplifier } from 'meshoptimizer';
const [src, dst] = process.argv.slice(2);
await MeshoptEncoder.ready; await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions([EXTMeshoptCompression, KHRMeshQuantization]).registerDependencies({ 'meshopt.encoder': MeshoptEncoder });
const doc = await io.read(src);
for (const mesh of doc.getRoot().listMeshes()) for (const p of mesh.listPrimitives()) { const n = p.getAttribute('NORMAL'); if (n) { p.setAttribute('NORMAL', null); n.dispose(); } }
// error는 방 크기에 대한 비율 (0.0004 ≈ 2mm). 라이트맵 UV 이음매는 meshopt가 지킨다
await doc.transform(prune(), dedup(), weld(), simplify({ simplifier: MeshoptSimplifier, ratio: 0, error: .0004, lockBorder: true }), reorder({ encoder: MeshoptEncoder }), quantize({ quantizePosition: 14, quantizeTexcoord: 14 }));
doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER });
await io.write(dst, doc);
const fs = await import('node:fs');
console.log(`${src} ${(fs.statSync(src).size / 1024).toFixed(0)} KB -> ${dst} ${(fs.statSync(dst).size / 1024).toFixed(0)} KB`);
