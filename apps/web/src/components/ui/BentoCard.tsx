import React from "react";

export function BentoCard({
  children,
  className = "",
  style,
}: {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <section className={`bento-card ${className}`.trim()} style={style}>
      {children}
    </section>
  );
}
