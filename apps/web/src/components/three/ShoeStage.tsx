"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { useDecisionStore } from "@/lib/store";

/**
 * 程序化低模结构鞋雕（纯几何，无外部资产、无 logo）。
 * 结构：双密度中底/深纹外底/防侧翻外延/TPU 后跟笼/中帮领/鞋舌/鞋带
 * hotspot: heel | lateral | tongue | null —— 对应结构 emissive 脉冲
 * 徽章「风格化结构示意，非真实商品复刻」由 DOM 层负责。
 */

const COLORS = {
  upper: "var(--color-border-interactive)",
  midsole: "#dce7ea",
  outsole: "#d89755",
  tpu: "#4c657c",
  accent: "var(--color-accent-primary)",
  bg: "var(--color-bg-subtle)",
};

function useHotspotPulse(hotspot: string | null, invalidate: () => void) {
  const pulse = useRef(0);
  useEffect(() => {
    if (!hotspot) {
      pulse.current = 0;
      invalidate();
      return;
    }
    let frame: number;
    const start = performance.now();
    const tick = () => {
      const t = (performance.now() - start) / 1600;
      if (t >= 1) {
        pulse.current = 0;
        invalidate();
        return;
      }
      pulse.current = Math.abs(Math.sin(t * Math.PI * 2)) * 0.6;
      invalidate();
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [hotspot, invalidate]);
  return pulse;
}

function ShoeModel({ hotspot }: { hotspot: string | null }) {
  const { invalidate } = useThree();
  const pulse = useHotspotPulse(hotspot, invalidate);
  const heelRef = useRef<THREE.Mesh>(null);
  const lateralRef = useRef<THREE.Mesh>(null);
  const tongueRef = useRef<THREE.Mesh>(null);

  const mats = useMemo(
    () => ({
      upper: new THREE.MeshStandardMaterial({ color: COLORS.upper, roughness: 0.72 }),
      midsole: new THREE.MeshStandardMaterial({ color: COLORS.midsole, roughness: 0.42 }),
      outsole: new THREE.MeshStandardMaterial({ color: COLORS.outsole, roughness: 0.85 }),
      tpu: new THREE.MeshStandardMaterial({ color: COLORS.tpu, metalness: 0.25, roughness: 0.5 }),
      accent: new THREE.MeshStandardMaterial({
        color: COLORS.accent,
        emissive: COLORS.accent,
        emissiveIntensity: 0,
        roughness: 0.4,
      }),
    }),
    [],
  );

  useFrame(() => {
    const targets: [React.RefObject<THREE.Mesh | null>, string][] = [
      [heelRef, "heel"],
      [lateralRef, "lateral"],
      [tongueRef, "tongue"],
    ];
    for (const [ref, key] of targets) {
      const mesh = ref.current;
      if (!mesh) continue;
      const mat = mesh.material as THREE.MeshStandardMaterial;
      if (hotspot === key) {
        mat.emissive = new THREE.Color(COLORS.accent);
        mat.emissiveIntensity = pulse.current;
      } else {
        mat.emissiveIntensity = 0;
      }
    }
  });

  // 鞋侧影 Shape：长 4.6 / 高 2.0 的流线轮廓
  const sideShape = useMemo(() => {
    const s = new THREE.Shape();
    s.moveTo(-2.3, 0);
    s.quadraticCurveTo(-2.4, 1.1, -1.7, 1.55); // 后跟隆起
    s.quadraticCurveTo(-1.0, 1.95, -0.2, 1.75); // 鞋领到足弓
    s.quadraticCurveTo(0.7, 1.5, 1.4, 0.95); // 鞋舌下坡
    s.quadraticCurveTo(2.1, 0.5, 2.3, 0.15); // 鞋头
    s.quadraticCurveTo(2.32, 0, 2.3, 0);
    s.lineTo(-2.3, 0);
    return s;
  }, []);

  const upperGeo = useMemo(() => {
    const geo = new THREE.ExtrudeGeometry(sideShape, {
      depth: 1.75,
      bevelEnabled: true,
      bevelThickness: 0.06,
      bevelSize: 0.06,
      bevelSegments: 3,
      curveSegments: 12,
    });
    geo.center();
    return geo;
  }, [sideShape]);

  return (
    <group position={[0, 0.1, 0]} rotation={[0, -0.5, 0]}>
      {/* 鞋面主体 */}
      <mesh geometry={upperGeo} material={mats.upper} position={[0, 0.85, 0]} />

      {/* 双密度中底（前后两块） */}
      <mesh material={mats.midsole} position={[-1.1, 0.18, 0]}>
        <boxGeometry args={[2.3, 0.38, 1.85]} />
      </mesh>
      <mesh material={mats.midsole} position={[1.25, 0.16, 0]}>
        <boxGeometry args={[2.3, 0.32, 1.8]} />
      </mesh>

      {/* 深纹外底 + 纹路凸起 */}
      <mesh material={mats.outsole} position={[0, -0.06, 0]}>
        <boxGeometry args={[4.7, 0.22, 1.9]} />
      </mesh>
      {Array.from({ length: 11 }, (_, i) => (
        <mesh key={`tread-${i}`} material={mats.outsole} position={[-2.1 + i * 0.42, -0.2, 0]}>
          <boxGeometry args={[0.22, 0.09, 1.7]} />
        </mesh>
      ))}

      {/* 防侧翻外延（lateral hotspot） */}
      <mesh ref={lateralRef} material={mats.tpu.clone()} position={[1.15, 0.1, 1.0]} rotation={[0, 0.15, 0]}>
        <boxGeometry args={[1.3, 0.3, 0.28]} />
      </mesh>

      {/* TPU 后跟笼（heel hotspot）：U 形三段 */}
      <group position={[-2.0, 0.75, 0]}>
        <mesh ref={heelRef} material={mats.tpu.clone()} position={[0, 0, 0]}>
          <boxGeometry args={[0.28, 1.3, 1.5]} />
        </mesh>
        <mesh material={mats.tpu} position={[0.18, 0.45, 0.72]}>
          <boxGeometry args={[0.3, 0.55, 0.2]} />
        </mesh>
        <mesh material={mats.tpu} position={[0.18, 0.45, -0.72]}>
          <boxGeometry args={[0.3, 0.55, 0.2]} />
        </mesh>
      </group>

      {/* 中帮领 */}
      <mesh material={mats.upper} position={[-1.35, 1.72, 0]}>
        <torusGeometry args={[0.62, 0.17, 8, 18, Math.PI * 1.2]} />
      </mesh>

      {/* 鞋舌（tongue hotspot） */}
      <mesh ref={tongueRef} material={mats.upper.clone()} position={[0.35, 1.45, 0]} rotation={[0, 0, -0.5]}>
        <boxGeometry args={[1.15, 0.5, 0.9]} />
      </mesh>

      {/* 鞋带 6 条 */}
      {Array.from({ length: 6 }, (_, i) => {
        const curve = new THREE.QuadraticBezierCurve3(
          new THREE.Vector3(-0.15 + i * 0.24, 1.32 - i * 0.09, 0.55),
          new THREE.Vector3(-0.1 + i * 0.24, 1.52 - i * 0.09, 0),
          new THREE.Vector3(-0.15 + i * 0.24, 1.32 - i * 0.09, -0.55),
        );
        return (
          <mesh key={`lace-${i}`} material={mats.midsole}>
            <tubeGeometry args={[curve, 12, 0.035, 6]} />
          </mesh>
        );
      })}
    </group>
  );
}

function ContactShadow() {
  const tex = useMemo(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 128;
    canvas.height = 128;
    const ctx = canvas.getContext("2d")!;
    const grad = ctx.createRadialGradient(64, 64, 8, 64, 64, 62);
    grad.addColorStop(0, "rgba(0,0,0,0.55)");
    grad.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 128, 128);
    return new THREE.CanvasTexture(canvas);
  }, []);
  return (
    <mesh position={[0, -0.28, 0]} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[6.5, 3.2]} />
      <meshBasicMaterial map={tex} transparent depthWrite={false} />
    </mesh>
  );
}

function Scene({ hotspot }: { hotspot: string | null }) {
  const { camera } = useThree();
  useEffect(() => {
    camera.position.set(5.2, 3.1, 6.4);
    camera.lookAt(0, 0.75, 0);
  }, [camera]);
  return (
    <>
      <ambientLight intensity={0.45} />
      <directionalLight position={[4, 6, 5]} intensity={1.2} />
      <directionalLight position={[-3, 2, -4]} intensity={0.3} color="var(--color-state-info)" />
      <ShoeModel hotspot={hotspot} />
      <ContactShadow />
    </>
  );
}

export function ShoeStageCanvas({ hotspot }: { hotspot: string | null }) {
  return (
    <Canvas
      frameloop="demand"
      role="img"
      aria-label="程序化球鞋结构示意，可通过适配矩阵查看等价文字信息"
      dpr={[1, 1.5]}
      gl={{ antialias: true, preserveDrawingBuffer: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.05 }}
      camera={{ fov: 30, position: [5.2, 3.1, 6.4] }}
      style={{ background: "var(--color-bg-subtle)", borderRadius: 12 }}
    >
      <Scene hotspot={hotspot} />
    </Canvas>
  );
}

/** 带徽章与降级的鞋台组件 */
const HOTSPOT_INFO: Record<string, { label: string; x: number; y: number }> = {
  heel: { label: "TPU 后跟笼 · heel", x: 36, y: 50 },
  lateral: { label: "防侧翻外延 · lateral", x: 166, y: 68 },
  tongue: { label: "鞋舌 / 脚背空间 · tongue", x: 92, y: 34 },
};

export default function ShoeStage({ hotspot }: { hotspot: string | null }) {
  const [failed, setFailed] = useState(false);
  const enabled3D = useDecisionStore((state) => state.enabled3D);
  const active = hotspot ? HOTSPOT_INFO[hotspot] : null;
  useEffect(() => {
    try {
      const c = document.createElement("canvas");
      const gl = c.getContext("webgl2") || c.getContext("webgl");
      if (!gl) setFailed(true);
      else gl.getExtension("WEBGL_lose_context")?.loseContext();
    } catch {
      setFailed(true);
    }
  }, []);

  return (
    <div className="relative h-60 w-full overflow-hidden rounded-xl">
      {failed || !enabled3D ? (
        <div
          className="flex h-full items-center justify-center bg-[var(--color-bg-subtle)] p-4 text-xs text-[var(--color-text-secondary)]"
          role="img"
          aria-label={`球鞋结构二维示意：防侧翻底座、双密度中底、TPU 后跟笼、中帮领和深纹外底${active ? `；当前聚焦 ${active.label}` : ""}`}
        >
          <div className="text-center">
            <svg aria-hidden="true" viewBox="0 0 240 100" className="mx-auto mb-3 h-20 w-48 fill-none stroke-[var(--color-accent-primary)] stroke-2">
              <path d="M25 62c38 3 55-18 63-43l25 12-5 24 78 17 24 15H25V62Z" />
              <path d="M25 75h185M70 55l45 8M86 43l35 10" stroke="#d89755" />
              <path d="M82 25l18 9-4 24-24-3Z" stroke="var(--color-state-info)" />
              {active && (
                <>
                  <circle cx={active.x} cy={active.y} r="9" className="animate-pulse" stroke="var(--color-accent-primary)" fill="var(--color-accent-primary)" fillOpacity="0.14" />
                  <circle cx={active.x} cy={active.y} r="2.5" fill="var(--color-accent-primary)" stroke="none" />
                </>
              )}
            </svg>
            <div>结构示意：防侧翻底座 / 双密度中底 / TPU 后跟笼 / 中帮领 / 深纹外底</div>
            <div className="mt-1 text-[10px] text-[var(--color-text-muted)]">{active ? `2D 等价聚焦：${active.label}` : "2D 降级保留全部结构信息；选择适配维度可查看对应焦点"}</div>
          </div>
        </div>
      ) : (
        <ShoeStageCanvas hotspot={hotspot} />
      )}
      <div className="pointer-events-none absolute bottom-2 left-3 rounded bg-[var(--color-bg-subtle)]/80 px-1.5 py-0.5 text-[11px] text-[var(--color-text-muted)]">
        风格化结构示意，非真实商品复刻
      </div>
    </div>
  );
}
