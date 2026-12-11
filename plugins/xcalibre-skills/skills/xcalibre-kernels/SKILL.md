---
name: xcalibre-kernels
description: Write idiomatic XCALibre.jl kernels and fused field loops. Use when adding, reviewing, or refactoring Julia code that uses xcal_foreach, KernelAbstractions.@kernel, XCALibre ScalarField/VectorField/Face*Field types, or GPU/CPU backend kernels in XCALibre.jl.
---

# XCALibre Kernel Style

Follow existing XCALibre patterns first. Keep kernels compact, typed where dispatch matters, with succinct action names (`update!`, `flux!`, `correct!`); add words only to disambiguate. For mesh float and integer types, see `xcalibre-mesh-types`.

## Choose the Kernel Form

- Prefer `xcal_foreach(field, config) do i ... end` for local fused field updates, especially combining several per-cell or per-face calculations in models/solvers:

```julia
xcal_foreach(k, config) do i
    g = gradU[i]
    divU[i] = tr(g)
    S = 0.5*(g + g') - divU[i]/3*I
    Pk[i] = sum(g .* (2*S))
    normU[i] = norm(U[i])
end
```

- Use `KernelAbstractions.@kernel` when the operation is reusable, needs explicit launch control, has multiple dispatch variants, touches sparse/raw arrays, or benefits from `@uniform`. Launch it from a public `function name!` wrapper; the implementation is `@kernel function _name!`, and its name stays the same across dispatch variants:

```julia
function name!(out, a::MyType, config)
    (; backend, workgroup) = config.hardware
    ndrange = length(out)
    kernel! = _name!(_setup(backend, workgroup, ndrange)...)
    kernel!(out, a)
end
```

```julia
@kernel function _flux!(phif, psif, rhof::ScalarDensity)
    i = @index(Global)
    @uniform faces = phif.mesh.faces
    @inbounds begin
        Sf = faces[i].area * faces[i].normal
        phif[i] = (psif[i] ⋅ Sf) * rhof[i]
    end
end

@kernel function _flux!(phif, psif, ::NoDensity)
    i = @index(Global)
    @uniform faces = phif.mesh.faces
    @inbounds begin
        Sf = faces[i].area * faces[i].normal
        phif[i] = psif[i] ⋅ Sf
    end
end
```

## Field and Vector Rules

- Pass XCALibre fields directly to kernels and index them directly (`phi[i]`, `U[i]`, `phif[i] = ...`); do not pass `field.values` or component arrays unless raw storage is truly needed.
- Use direct vector/matrix algebra with StaticArrays: `a ⋅ b`, `norm(U[i])`, `tr(gradU[i])`, `g + g'`, `0.5*(g - g')`. Write dot products with infix `⋅`, not `dot(a, b)`.
- Do not expand vector operations into `x/y/z` components, except for `Atomix.@atomic` on individual vector components, where each component is updated separately.

## Pitfalls (hard-won)

- NO anonymous closures/captured lambdas inside `@kernel` - GPU compile fails. The `xcal_foreach do` block is the sanctioned closure form.
- Any custom struct passed into a kernel needs `Adapt.@adapt_structure` and concrete field types.
- Loop pattern by face class: INTERNAL faces → cell-based loops (no atomics); BOUNDARY faces → face-based loops with `Atomix.@atomic`. Boundary faces are `1:n_bfaces` in `mesh.faces`; internal faces follow (`+n_bfaces` offset).
- `@synchronize` splits the kernel body - never place it inside divergent branches/loops; `@localmem` element types must be compile-time (type param or `Val`, never runtime `eltype`).
- Kernels are distribution-oblivious: ghost cells are ordinary cells, never MPI inside a kernel; halo `sync!` belongs at solver seams, not in kernels.
