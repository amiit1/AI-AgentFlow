"use client";

import React, { useMemo } from "react";
import { createAvatar } from "@dicebear/core";
import { notionists } from "@dicebear/collection";
import Image from "next/image";

interface DiceAvatarProps {
  seed: string;
  size?: number;
  className?: string;
}

export function DiceAvatar({ seed, size = 40, className = "" }: DiceAvatarProps) {
  const avatarSvg = useMemo(() => {
    return createAvatar(notionists, {
      seed: seed || "mediflow",
      backgroundColor: ["b6e3f4", "c0aede", "d1d4f9", "ffd5dc", "ffdfbf"],
    }).toDataUri();
  }, [seed]);

  return (
    <div 
      className={`rounded-full overflow-hidden border-2 border-background shadow-sm ${className}`}
      style={{ width: size, height: size }}
    >
      <img 
        src={avatarSvg} 
        alt={`Avatar for ${seed}`} 
        width={size} 
        height={size}
      />
    </div>
  );
}
