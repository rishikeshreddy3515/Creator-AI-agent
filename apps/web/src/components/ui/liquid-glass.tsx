import React from "react";
import { BarChart3, Bell, Flame, Sparkles, Video, Wallet } from "lucide-react";

export interface GlassEffectProps {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
  href?: string;
  target?: string;
  onClick?: React.MouseEventHandler<HTMLDivElement>;
}

export interface DockIcon {
  src?: string;
  icon?: React.ReactNode;
  alt: string;
  active?: boolean;
  onClick?: () => void;
}

export const GlassEffect: React.FC<GlassEffectProps> = ({
  children,
  className = "",
  style = {},
  href,
  target = "_blank",
  onClick,
}) => {
  const glassStyle: React.CSSProperties = {
    boxShadow:
      "inset 0 1px 0 rgba(255, 255, 255, 0.18), inset 0 -1px 0 rgba(255, 255, 255, 0.05), 0 12px 32px rgba(0, 0, 0, 0.35)",
    transitionTimingFunction: "cubic-bezier(0.175, 0.885, 0.32, 2.2)",
    ...style,
  };

  const content = (
    <div
      onClick={onClick}
      className={`relative flex font-semibold overflow-hidden text-inherit cursor-pointer transition-all duration-700 ${className}`}
      style={glassStyle}
    >
      {/* Glass Distortion & Blur Layers */}
      <div
        className="absolute inset-0 z-0 overflow-hidden rounded-[inherit]"
        style={{
          backdropFilter: "blur(14px) saturate(165%)",
          WebkitBackdropFilter: "blur(14px) saturate(165%)",
          filter: "url(#glass-distortion)",
          isolation: "isolate",
        }}
      />
      <div
        className="absolute inset-0 z-10 rounded-[inherit]"
        style={{
          background:
            "linear-gradient(145deg, rgba(255, 255, 255, 0.11), rgba(255, 255, 255, 0.03) 48%, rgba(255, 255, 255, 0.06))",
        }}
      />
      <div
        className="absolute inset-0 z-20 rounded-[inherit] overflow-hidden pointer-events-none"
        style={{
          boxShadow:
            "inset 1px 1px 0 0 rgba(255, 255, 255, 0.24), inset -1px -1px 0 0 rgba(255, 255, 255, 0.08)",
        }}
      />

      {/* Content */}
      <div className="relative z-30 w-full">{children}</div>
    </div>
  );

  return href ? (
    <a href={href} target={target} rel="noopener noreferrer" className="block">
      {content}
    </a>
  ) : (
    content
  );
};

export const GlassDock: React.FC<{
  icons: DockIcon[];
  href?: string;
  className?: string;
}> = ({ icons, href, className = "" }) => (
  <GlassEffect
    href={href}
    className={`rounded-3xl p-2.5 hover:p-3 hover:rounded-4xl ${className}`.trim()}
  >
    <div className="flex items-center justify-center gap-2 rounded-3xl px-1.5 py-0.5 overflow-hidden">
      {icons.map((icon, index) => (
        <button
          key={`${icon.alt}-${index}`}
          type="button"
          title={icon.alt}
          aria-label={icon.alt}
          onClick={(e) => {
            if (icon.onClick) {
              e.stopPropagation();
              icon.onClick();
            }
          }}
          className={`flex h-11 w-11 items-center justify-center rounded-2xl border transition-all duration-500 hover:scale-110 cursor-pointer ${
            icon.active
              ? "border-[#CF9BF5] bg-[#CF9BF5]/20 text-[#CF9BF5]"
              : "border-white/10 bg-white/5 text-white/85 hover:border-white/25 hover:text-white"
          }`}
          style={{
            transformOrigin: "center center",
            transitionTimingFunction: "cubic-bezier(0.175, 0.885, 0.32, 2.2)",
          }}
        >
          {icon.icon ? (
            icon.icon
          ) : icon.src ? (
            <img src={icon.src} alt={icon.alt} className="h-8 w-8 object-contain" />
          ) : null}
        </button>
      ))}
    </div>
  </GlassEffect>
);

export const GlassButton: React.FC<{
  children: React.ReactNode;
  href?: string;
  onClick?: () => void;
  className?: string;
}> = ({ children, href, onClick, className = "" }) => (
  <GlassEffect
    href={href}
    onClick={onClick}
    className={`rounded-3xl px-7 py-3.5 hover:px-8 hover:rounded-4xl overflow-hidden ${className}`.trim()}
  >
    <div
      className="flex items-center justify-center gap-2 transition-all duration-500 hover:scale-[0.98]"
      style={{
        transitionTimingFunction: "cubic-bezier(0.175, 0.885, 0.32, 2.2)",
      }}
    >
      {children}
    </div>
  </GlassEffect>
);

export const GlassFilter: React.FC = () => (
  <svg
    aria-hidden="true"
    style={{
      position: "absolute",
      width: 0,
      height: 0,
      overflow: "hidden",
      pointerEvents: "none",
    }}
  >
    <filter
      id="glass-distortion"
      x="0%"
      y="0%"
      width="100%"
      height="100%"
      filterUnits="objectBoundingBox"
    >
      <feTurbulence
        type="fractalNoise"
        baseFrequency="0.001 0.005"
        numOctaves="1"
        seed="17"
        result="turbulence"
      />
      <feComponentTransfer in="turbulence" result="mapped">
        <feFuncR type="gamma" amplitude="1" exponent="10" offset="0.5" />
        <feFuncG type="gamma" amplitude="0" exponent="1" offset="0" />
        <feFuncB type="gamma" amplitude="0" exponent="1" offset="0.5" />
      </feComponentTransfer>
      <feGaussianBlur in="turbulence" stdDeviation="3" result="softMap" />
      <feSpecularLighting
        in="softMap"
        surfaceScale="5"
        specularConstant="1"
        specularExponent="100"
        lightingColor="white"
        result="specLight"
      >
        <fePointLight x="-200" y="-200" z="300" />
      </feSpecularLighting>
      <feComposite
        in="specLight"
        operator="arithmetic"
        k1="0"
        k2="1"
        k3="1"
        k4="0"
        result="litImage"
      />
      <feDisplacementMap
        in="SourceGraphic"
        in2="softMap"
        scale="45"
        xChannelSelector="R"
        yChannelSelector="G"
      />
    </filter>
  </svg>
);

export const Component = () => {
  const dockIcons: DockIcon[] = [
    { icon: <Sparkles size={20} />, alt: "Today picks", active: true },
    { icon: <Wallet size={20} />, alt: "Cash & deals" },
    { icon: <Flame size={20} />, alt: "6-day trends" },
    { icon: <Video size={20} />, alt: "Video briefs" },
    { icon: <BarChart3 size={20} />, alt: "Performance" },
    { icon: <Bell size={20} />, alt: "Alerts" },
  ];

  return (
    <div
      className="min-h-screen flex items-center justify-center relative overflow-hidden w-full p-6"
      style={{
        background:
          "radial-gradient(900px 600px at 78% 8%, rgba(207, 155, 245, 0.24), transparent 70%), radial-gradient(800px 700px at 8% 90%, rgba(185, 212, 90, 0.16), transparent 70%), #121214",
      }}
    >
      <GlassFilter />

      <div className="flex flex-col gap-6 items-center justify-center w-full max-w-xl">
        <GlassDock icons={dockIcons} />
        <GlassButton>
          <span className="text-base text-white font-medium">
            One video worth making today.
          </span>
        </GlassButton>
      </div>
    </div>
  );
};

export default Component;
