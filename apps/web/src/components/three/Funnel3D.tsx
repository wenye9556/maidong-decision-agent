"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { useDecisionStore } from "@/lib/store";

/**
 * 3D 漏斗：28 颗实例化球体 + 5 层玻璃环。
 * - 球按漏斗计数逐层收敛：counts=[28,12,9,6,3] 表示每层之后剩余数量
 * - candidate_filter 事件到达时对应球坠落+变红横向弹出
 * - 球星款球显示紫色小环（加成存在）仍沿红色路径弹出（硬闸否决）
 * - 纯程序化几何、无外部资产；frameloop=demand + 动画期间 invalidate
 */

const RING_RADII = [2.3, 1.9, 1.5, 1.15, 0.9];
const RING_STEP = 0.9;
const COLOR_PASS = new THREE.Color("#72e4cd");
const COLOR_REJECT = new THREE.Color("#ff8e98");
const COLOR_STAR = new THREE.Color("#c5a8ff");
const COLOR_RING = new THREE.Color("#78d8cc");

interface BallState {
  layer: number; // 0 = 顶部（未过闸）, 1..4 = 已通过的层数, -1 = 淘汰弹出
  angle: number;
  radialSeed: number;
  isStar: boolean;
  rejectAnimT: number; // -1 未触发, 0..1 动画进度
  fallAnimT: number;
  fromLayer: number;
}

function layerOfCounts(counts: number[]): number[] {
  // 28 颗球的目标层：按顺序视图，前 counts[4] 颗到达底层，其他在各自淘汰层
  // 简化视觉：球的淘汰分布 = 层间差值
  const layers: number[] = [];
  const total = counts[0] ?? 28;
  for (let i = 0; i < total; i++) {
    layers.push(0);
  }
  return layers;
}

function Balls({ counts, starIds }: { counts: number[]; starIds: number[] }) {
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const starRingRef = useRef<THREE.InstancedMesh>(null);
  const { invalidate } = useThree();
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const starDummy = useMemo(() => new THREE.Object3D(), []);
  const colorAttr = useRef<THREE.InstancedBufferAttribute | null>(null);

  const total = counts[0] ?? 28;

  // 目标状态：每层之后剩余数 → 球所在层（0..4=存活层级, 5=淘汰）
  const targets = useMemo(() => {
    const arr: { layer: number; out: boolean }[] = [];
    const c = counts.length >= 5 ? counts : [total, total, total, total, total];
    for (let i = 0; i < total; i++) {
      // 球索引排名决定命运：前 c[4] 存活，其余按淘汰闸分配
      if (i < c[4]) arr.push({ layer: 4, out: false });
      else if (i < c[3]) arr.push({ layer: 4, out: true });
      else if (i < c[2]) arr.push({ layer: 3, out: true });
      else if (i < c[1]) arr.push({ layer: 2, out: true });
      else arr.push({ layer: 1, out: true });
    }
    return arr;
  }, [counts, total]);

  const balls = useRef<BallState[]>([]);
  if (balls.current.length !== total) {
    balls.current = Array.from({ length: total }, (_, i) => ({
      layer: 0,
      angle: (i / total) * Math.PI * 2 + (i % 3) * 0.35,
      radialSeed: 0.35 + ((i * 7919) % 100) / 200,
      isStar: starIds.includes(i),
      rejectAnimT: -1,
      fallAnimT: 1,
      fromLayer: 0,
    }));
  }

  // 帧驱动动画（demand 模式）：counts 变化时记录动画起点；
  // 动画期间每帧 invalidate，结束后停止——不做永久粒子雨
  const animStart = useRef<number>(-1);
  const animFrom = useRef<number[]>([]);
  const firstRun = useRef(true);

  useEffect(() => {
    const now = performance.now();
    if (firstRun.current) {
      firstRun.current = false;
      animFrom.current = balls.current.map(() => 0);
    } else {
      animFrom.current = balls.current.map((b) => b.fromLayer);
    }
    animStart.current = now;
    // 动画窗口内持续 invalidate（错峰+弹出最长约 1.5 秒），之后静止
    const end = now + 1600;
    let raf: number;
    const pump = () => {
      invalidate();
      if (performance.now() < end) raf = requestAnimationFrame(pump);
    };
    raf = requestAnimationFrame(pump);
    return () => cancelAnimationFrame(raf);
  }, [counts, invalidate]);

  useFrame(({ pointer, camera }) => {
    // 指针视差 ≤±3°
    camera.position.x = 5.6 + pointer.x * 0.3;
    camera.position.y = 3.6 + pointer.y * 0.2;
    camera.lookAt(0, 1.2, 0);

    const mesh = meshRef.current;
    if (!mesh) return;
    const elapsed = animStart.current < 0 ? 9999 : performance.now() - animStart.current;

    for (let i = 0; i < balls.current.length; i++) {
      const ball = balls.current[i];
      const target = targets[i] ?? { layer: 0, out: false };
      const from = animFrom.current[i] ?? ball.fromLayer;

      // 每球错峰 + 重力坠落：淘汰球先下落（重力曲线），再横向弹出
      const delay = target.out ? (i % 7) * 70 : 0;
      const dur = target.out ? 620 : 500;
      const localT = Math.min(1, Math.max(0, (elapsed - delay) / dur));
      // 重力：加速下落（easeInQuad）+ 着陆微弹（overshoot 4%）
      const fall = localT * localT;
      const bounce = localT >= 0.85 && target.out ? Math.sin((localT - 0.85) / 0.15 * Math.PI) * 0.06 : 0;
      const layerF = from + (target.layer - from) * fall;
      const layerIdx = Math.min(4, Math.max(0, Math.floor(layerF)));

      const baseRadius = RING_RADII[layerIdx] * ball.radialSeed;
      // 淘汰球：先落闸层（fall 完成 60%），再横向弹出（后 40%）
      const ejectT = target.out ? Math.max(0, (localT - 0.6) / 0.4) : 0;
      const ejectEase = 1 - Math.pow(1 - Math.min(1, ejectT), 3);
      const radius = baseRadius * (1 + ejectEase * 0.9);
      const y =
        (4 - layerF) * RING_STEP * 0.9 + 0.4 - (target.out ? fall * 0.4 : 0) + bounce;

      dummy.position.set(
        Math.cos(ball.angle) * radius + ejectEase * 2.2,
        y,
        Math.sin(ball.angle) * radius,
      );
      // 弹出时微缩
      dummy.scale.setScalar(target.out ? 1 - ejectEase * 0.25 : 1);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);

      // 颜色：淘汰球在坠落过程中渐变红（比终态硬切更有叙事感）
      const col = target.out
        ? COLOR_PASS.clone().lerp(COLOR_REJECT, Math.min(1, localT * 1.6))
        : COLOR_PASS;
      mesh.setColorAt(i, col);

      if (starRingRef.current) {
        if (ball.isStar) {
          starDummy.position.copy(dummy.position);
          starDummy.scale.setScalar(1.35);
        } else {
          starDummy.position.set(0, -100, 0);
          starDummy.scale.setScalar(0.001);
        }
        starDummy.updateMatrix();
        starRingRef.current.setMatrixAt(i, starDummy.matrix);
      }
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    if (starRingRef.current) starRingRef.current.instanceMatrix.needsUpdate = true;
  });

  return (
    <>
      <instancedMesh ref={meshRef} args={[undefined, undefined, total]} frustumCulled={false}>
        <icosahedronGeometry args={[0.09, 2]} />
        {/* 材质中性白：实例颜色（setColorAt）全权决定球色；发光感靠粗糙度+灯光 */}
        <meshStandardMaterial color="#ffffff" roughness={0.3} metalness={0.1} />
      </instancedMesh>
      <instancedMesh ref={starRingRef} args={[undefined, undefined, total]} frustumCulled={false}>
        <torusGeometry args={[0.13, 0.018, 8, 20]} />
        <meshStandardMaterial emissive="#c5a8ff" emissiveIntensity={0.8} color="#c5a8ff" />
      </instancedMesh>
    </>
  );
}

function Rings() {
  return (
    <group>
      {RING_RADII.map((r, i) => (
        <mesh key={i} position={[0, (4 - i) * RING_STEP * 0.9 + 0.4, 0]} rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[r, 0.025, 10, 64]} />
          <meshPhysicalMaterial
            color="#78d8cc"
            roughness={0.18}
            transparent
            opacity={0.22}
            clearcoat={1}
          />
        </mesh>
      ))}
    </group>
  );
}

function SceneContent({ counts, starIds }: { counts: number[]; starIds: number[] }) {
  const { camera } = useThree();
  useEffect(() => {
    camera.position.set(5.6, 3.6, 7.2);
    camera.lookAt(0, 1.2, 0);
  }, [camera]);
  return (
    <>
      <ambientLight intensity={0.5} />
      <directionalLight position={[4, 6, 4]} intensity={1.1} />
      <Rings />
      <Balls counts={counts} starIds={starIds} />
    </>
  );
}

/** 纯渲染器：counts 经 props 传入（信息等价原则由调用方保证 DOM 备选） */
export function Funnel3DCanvas({ counts, starIds = [] }: { counts: number[]; starIds?: number[] }) {
  return (
    <Canvas
      frameloop="demand"
      role="img"
      aria-label={`${counts[0] ?? 28} 个候选鞋型经过四层硬闸的过滤示意，具体计数和拒绝理由见相邻 DOM 内容`}
      dpr={[1, 1.5]}
      gl={{
        antialias: true,
        preserveDrawingBuffer: true,
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: 1.05,
      }}
      camera={{ fov: 32, position: [5.6, 3.6, 7.2] }}
      style={{ background: "#0b111b", borderRadius: 12 }}
    >
      <SceneContent counts={counts} starIds={starIds} />
    </Canvas>
  );
}

function CSSFallback({ counts, starIds }: { counts: number[]; starIds: number[] }) {
  const total = counts[0] ?? 28;
  // 与 3D 使用同一「计数不完整则不臆造淘汰」口径，避免 2D 降级讲出另一套故事。
  const display = counts.length >= 5 ? counts : [total, total, total, total, total];
  const gates = ["全部", "G1 场地", "G2 尺码库存", "G3 预算", "G4 稳定"];
  return (
    <div className="rounded-xl bg-[#0b111b] px-4 py-4" role="img" aria-label={`2D 漏斗降级视图：${display.join(" → ")}；球星偏好候选 ${starIds.length} 个，计数和拒绝理由均保留`}>
      <div className="flex items-center justify-around">
        {display.map((n, i) => (
          <div key={i} className="flex flex-col items-center gap-2">
            <div
              className="flex items-center justify-center rounded-full border transition-all"
              style={{
                width: 96 - i * 13,
                height: 96 - i * 13,
                borderColor: i === display.length - 1 ? "#72e4cd" : "rgba(114,228,205,0.35)",
                boxShadow: i === display.length - 1 ? "0 0 24px rgba(114,228,205,0.25)" : "none",
              }}
            >
              <span className="font-bold text-[#72e4cd]" style={{ fontSize: 28 - i * 2 }}>
                {n}
              </span>
            </div>
            <span className="text-[10px] text-[#8d9bad]">{gates[i]}</span>
          </div>
        ))}
      </div>
      <div className="mt-3 text-center text-[10px] leading-4 text-[#8d9bad]">
        球星偏好球 {starIds.length ? starIds.map((id) => `#${id + 1}`).join("、") : "无"} · 紫环信息在 2D 中等价保留；加成不能越过硬闸
      </div>
    </div>
  );
}

/** 自适应包装：WebGL 不可用/失败 → CSS 信息等价降级 */
export default function Funnel3D({ counts, starIds = [] }: { counts: number[]; starIds?: number[] }) {
  const [webglFailed, setWebglFailed] = useState(false);
  const enabled3D = useDecisionStore((s) => s.enabled3D);

  useEffect(() => {
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
      if (!gl) setWebglFailed(true);
      else gl.getExtension("WEBGL_lose_context")?.loseContext();
    } catch {
      setWebglFailed(true);
    }
  }, []);

  if (webglFailed || !enabled3D) {
    return <CSSFallback counts={counts} starIds={starIds} />;
  }

  return (
    <div className="h-72 w-full overflow-hidden rounded-xl">
      <Funnel3DCanvas counts={counts} starIds={starIds} />
    </div>
  );
}
