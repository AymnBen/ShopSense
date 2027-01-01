import React from "react";
export function Product({ item }) {
  let [type, n] = item.ref.split("-"),
    id = React.useId().replaceAll(":", ""),
    a = ["#5864ec", "#00857b", "#bd5833", "#354d80", "#9763cf"][+n % 5],
    url = (k) => "url(#" + id + k + ")";
  return (
    <svg
      className="product"
      viewBox="0 0 250 164"
      role="img"
      aria-label={item.name}
    >
      <defs>
        <linearGradient id={id + "m"} x2=".86" y2=".6">
          <stop stopColor="#d2d9e3" />
          <stop offset=".4" stopColor="#747f94" />
          <stop offset="1" stopColor="#242638" />
        </linearGradient>
        <linearGradient id={id + "d"} x2=".8" y2="1">
          <stop stopColor="#101432" />
          <stop offset=".6" stopColor={a} />
          <stop offset="1" stopColor="#dfe9ff" />
        </linearGradient>
        <radialGradient id={id + "s"}>
          <stop stopColor="#19264f" stopOpacity=".28" />
          <stop offset="1" stopColor="#26355e" stopOpacity="0" />
        </radialGradient>
        <clipPath id={id + "c"}>
          <rect x="0" y="0" width="100" height="100" rx="4" />
        </clipPath>
      </defs>
      <ellipse cx="125" cy="144" rx="106" ry="12" fill={url("s")} />
      {["PC", "SP", "TB"].includes(type) ? (
        <g
          transform={
            type === "PC"
              ? "translate(42 23) scale(1.66 1.1)"
              : type === "SP"
                ? "rotate(10 125 80) translate(100 10) scale(.68 1.35)"
                : "rotate(-9 125 80) translate(74 11) scale(1.03 1.32)"
          }
        >
          <rect
            x="-4"
            y="-4"
            width="108"
            height="108"
            rx="7"
            fill="#171b2d"
            stroke={url("m")}
            strokeWidth="2"
          />
          <g clipPath={"url(#" + id + "c)"}>
            <rect width="100" height="100" fill={url("d")} />
            {[0, 1, 2, 3, 4, 5, 6].map((i) => (
              <ellipse
                key={i}
                cx={85 - i * 7}
                cy={120 - i * 8}
                rx={100 - i * 6}
                ry={36 - i * 1.5}
                transform="rotate(-44 50 50)"
                stroke="#ebfaff"
                strokeOpacity=".52"
                strokeWidth=".65"
                fill={url("d")}
              />
            ))}
          </g>
          {type === "SP" && (
            <rect x="34" y="3" width="32" height="4" rx="2" fill="#10142a" />
          )}
          {type === "PC" && (
            <>
              <path
                d="M-4 103 H104 L118 112 Q118 116 112 116 H-12 Q-18 116 -18 112Z"
                fill={url("m")}
              />
              <path
                d="M-18 112 H118 M38 105 H62"
                stroke="#cbd4df"
                strokeWidth="1.5"
              />
            </>
          )}
        </g>
      ) : type === "AU" ? (
        <g transform="rotate(14 125 82)">
          <path
            d="M65 105V77a60 60 0 0 1 120 0v28"
            fill="none"
            stroke="#15172b"
            strokeWidth="18"
          />
          <path
            d="M65 105V77a60 60 0 0 1 120 0v28"
            fill="none"
            stroke={url("m")}
            strokeWidth="12"
          />
          {[0, 1].map((i) => (
            <g key={i} transform={i ? "translate(250 0) scale(-1 1)" : ""}>
              <rect
                x="65"
                y="76"
                width="33"
                height="66"
                rx="15"
                fill="#1d2335"
              />
              <rect
                x="49"
                y="80"
                width="32"
                height="57"
                rx="14"
                fill={url("m")}
              />
              <rect x="48" y="88" width="17" height="40" rx="8" fill={a} />
            </g>
          ))}
        </g>
      ) : item.specs.Type === "clavier" ? (
        <g transform="rotate(-12 125 82)">
          <rect x="17" y="37" width="216" height="91" rx="9" fill={url("m")} />
          {Array.from({ length: 60 }, (_, i) => (
            <rect
              key={i}
              x={23 + (i % 12) * 17}
              y={43 + Math.floor(i / 12) * 16}
              width="15"
              height="14"
              rx="3"
              fill={i % 13 ? "#f2f5fe" : a}
            />
          ))}
        </g>
      ) : (
        <g transform="rotate(22 125 82)">
          <rect x="82" y="16" width="86" height="130" rx="42" fill={url("m")} />
          <rect x="82" y="16" width="80" height="125" rx="40" fill={url("d")} />
          <path d="M122 16v63" stroke="#232843" />
          <rect x="117" y="37" width="10" height="23" rx="5" fill="#1a1a33" />
        </g>
      )}
    </svg>
  );
}
