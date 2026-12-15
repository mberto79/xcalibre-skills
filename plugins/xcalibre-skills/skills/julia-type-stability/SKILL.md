---
name: julia-type-stability
description: Keep Julia hot code type-stable across float and integer types (Float32/Float64, Int32/Int64). Use when writing, reviewing or refactoring per-element loops, kernels or numerical methods in XCALibre.jl that must run in the precision of their inputs.
---

# Julia type stability

Numerical code runs in the precision of its data: a Float32 input must not produce Float64 arithmetic, and an index type chosen at run time must not reach a hot loop.

```julia
@inline function f(x::AbstractVector{T}, a::T, i::I) where {T<:AbstractFloat,I<:Integer}
    s = zero(T)
    ...
    return T(0.5)*s
end
```

## Rules

- Carry element types as method parameters (`where {T,I}`), bound from the argument that drives the arithmetic: the data being computed on, or its storage. Do not recover them inside hot loops with `eltype`, `typeof` or `oftype`.
- Write constants in the working type: `zero(T)`, `one(T)`, `T(0.5)`, `eps(T)`, `max(x, zero(x))`. Literals such as `0.0`, `0.5`, `eps()` and `max(x, 0.0)` promote Float32 to Float64.
- Cast only what is not already typed: literals, user-supplied constants and values from configuration. Values read from typed arrays and structs need no cast.
- Return the working type from methods that callers combine with typed data, so a literal inside does not change the caller's precision.
- Parameters of a type, such as `N` and `I` in `SVector{N,I}`, must be known at compile time. A value computed at run time there silently makes the code type-unstable.
- Structs used in hot code have concrete field types, or type parameters for them; never abstract field types.
- Check with `@code_warntype` or `JET.@report_opt` on a small call; measure with `julia-benchmarking` when the effect on time is uncertain.
