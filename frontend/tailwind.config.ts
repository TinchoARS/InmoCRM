import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#f6f2eb",
        surface: "#fffefa",
        field: "#fbf7f1",
        muted: "#efe9df",
        hover: "#f4e9df",
        selected: "#f1ddd2",
        line: "#e6dcd0",
        edge: "#c8b9a9",
        ink: "#252821",
        copy: "#44483f",
        secondary: "#55594f",
        subtle: "#66695f",
        brand: {
          DEFAULT: "#98472f",
          strong: "#7e3825",
          soft: "#f5e4d9"
        },
        forest: {
          DEFAULT: "#25382f",
          deep: "#1d2c25",
          soft: "#e5ece2"
        },
        berry: { DEFAULT: "#724966", soft: "#f3e7ef" },
        ocean: { DEFAULT: "#365d73", soft: "#e5eef3" },
        honey: { DEFAULT: "#775420", soft: "#f7edd5" },
        danger: { DEFAULT: "#a0323f", line: "#bd5863", soft: "#fae6e8" },
        success: { DEFAULT: "#335e47", line: "#aac4b1", soft: "#e4efe6" }
      },
      fontFamily: { display: ["Georgia", "serif"] },
      boxShadow: {
        soft: "0 2px 4px rgb(60 44 28 / 0.03), 0 10px 28px rgb(60 44 28 / 0.045)",
        lifted: "0 14px 38px rgb(60 44 28 / 0.10)"
      }
    }
  },
  plugins: []
};

export default config;
