---
name: xcalibre-mesh-types
description: Use when writing, reviewing, or refactoring XCALibre.jl functions or kernels that accept Mesh2/Mesh3, Cell, Face2D, Face3D, or mesh-derived scalar/index values and need type-stable Float32/Float64 and Int32/Int64 behavior.
---

# XCALibre Mesh Type Parameters

Carry mesh numeric types as method parameters instead of recovering them inside hot code. Bind the float type from the object that drives the arithmetic - geometry or storage:

```julia
@inline function f(cell::Cell{TF}, face::Face3D{TF}, i::TI) where {TF,TI}
    z = zero(TF)
    ...
end
# sparse or field storage: bind the element type, e.g. nzval::AbstractArray{TF}
```

## Rules

- Geometry drives the type: `cell::Cell{TF}`, `face::Face2D{TF}` / `face::Face3D{TF}`. Storage drives it: `array::AbstractArray{TF}`.
- Use `cellID::TI`, `fID::TI`, `i::TI`, or separate integer parameters when the index type matters.
- Emit `zero(TF)`, `one(TF)`, `TF(0.5)` and `TF(value)` in generated code and kernels. Avoid `0.0`, `1.0`, `0.5`, `eps()` and `max(x, 0.0)` in hot paths; use `zero(x)`, `one(x)`, `TF(0.5)`, `eps(x)` and `max(x, zero(x))`.
- Prefer type parameters in the signature over calling `_get_float(mesh)`, `eltype(...)` or `oftype(...)` inside per-cell/per-face loops.
- Cast convention: do NOT wrap field/face/cell accesses in `TF()` - they are already typed. DO cast `ConstantScalar` properties, numeric literals, `cell_nsign`, and BC values.
- `SVector{N,TI}`: both `N` and `TI` must be compile-time (type parameters). A runtime `TI` (e.g. from `_get_int(mesh)`) silently kills type stability.

## Boundary conditions

Boundary condition methods expose the mesh scalar and index types in the generated signature and cast their result, so a Float32 mesh never returns Float64 coefficients from a numeric literal:

```julia
@inline function (bc::BC)(
    term::Operator{F,P,I,Op}, colval, rowptr, nzval,
    cellID::TI, zcellID::TZI, cell::Cell{TF}, face, fID::TFI, i::TBI,
    component, time,
) where {F,P,I,TF,TI,TZI,TFI,TBI}
    ap, bp = ...
    return TF(ap), TF(bp)
end
```
