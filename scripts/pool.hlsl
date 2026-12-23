// Advected, domain-warped value noise. Each tongue has its own phase and speed.
struct FuelNoise {
    float hash(float2 p) {
        float3 v = frac(float3(p.xyx) * float3(.1031,.1030,.0973));
        v += dot(v,v.yzx + 33.33);
        return frac((v.x+v.y)*v.z);
    }
    float noise(float2 p) {
        float2 i = floor(p), f = frac(p);
        f *= f*(3.-2.*f);
        return lerp(lerp(hash(i),hash(i+float2(1,0)),f.x),
                    lerp(hash(i+float2(0,1)),hash(i+1.),f.x),f.y);
    }
    float fbm(float2 p) {
        return .54*noise(p)+.27*noise(2.07*p)+.13*noise(4.21*p)+.06*noise(8.47*p);
    }
};
FuelNoise fuel;
float id = floor(UV.x);
float2 st = float2(frac(UV.x),1.-UV.y);
float t = ClockSec*(1.9+frac(id*.618));
// Retain the original profile below 15 degrees. Above 44 degrees all
// visible fire comes from the bed and three turbulent horizontal slices.
float overhead = smoothstep(.26, .69, abs(EyeDir.z));
if (id > 17.5) {
    if (overhead <= 0.) return float3(0.,0.,0.);
    float layer = id - 18.;
    float2 q = 2.*st - 1.;
    float age = ClockSec*1.65 - layer*.23;
    float2 p = q*3.1 + float2(.38*age,-.73*age);
    float2 drift = float2(fuel.noise(p),fuel.noise(p+31.7)) - .5;
    float swirl = fuel.fbm(q*4.6 + 2.2*drift + float2(-age,.45*age));
    float edge = length(q+.20*drift);
    float envelope = 1.-smoothstep(.59-.12*layer,.96-.095*layer,edge);
    envelope *= 1.-smoothstep(.82,.95,max(abs(q.x),abs(q.y)));
    float heat = smoothstep(.25+.092*layer,.68+.085*layer,swirl);
    float3 tint = lerp(float3(2.4,.22,.012),float3(4.,1.95,.36),heat*heat);
    return overhead*envelope*heat*tint;
}
if(id < .5) {
    float2 q = 2.*st-1.;
    float n = fuel.fbm(q*4.+t*.42);
    float edge = length(q)+.37*(n-.5);
    float heat = (1.-smoothstep(.66,.97,edge))*smoothstep(.23,.72,n);
    return heat * float3(2.7,.32,.025);
}
if (overhead >= 1.) return float3(0.,0.,0.);
float y = st.y;
float2 p = st*float2(3.2,2.1)+float2(id*7.,-t);
float sway = fuel.fbm(p*.73+float2(0,-t*.16))-.5;
float x = abs(2.*st.x-1. + sway*(.45+y));
float n = fuel.fbm(p+float2(1.7*sway,.8*sway));
float d = .76 - y - x*(.60+.35*y) + 1.32*(n-.5);
float a = smoothstep(-.09,.12,d)*(1.-smoothstep(.78,1.,y))*(1.-smoothstep(.76,1.,abs(2.*st.x-1.)));
float3 c = lerp(float3(1.6,.09,.007),float3(4.,1.35,.09),smoothstep(.03,.46,d));
// Feather the bottom of each tongue through the transition.
a *= (1.-overhead)*lerp(1.,smoothstep(0.,.24,y),saturate(2.*overhead));
return a*(c+float3(1.,1.5,.65)*smoothstep(.48,.91,d));
