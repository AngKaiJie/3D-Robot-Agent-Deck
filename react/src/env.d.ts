declare module "virtual:models" {
  /** Every .glb and .gltf in the repo (outside react/), by path, with its screenshots/ picture if it has one. */
  export const models: { path: string; picture?: string }[]
}
