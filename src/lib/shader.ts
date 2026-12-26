/** GLSL code that the pictures on the landing page share. */

const VERTEX = `#version 300 es
void main() {
  vec2 corner = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  gl_Position = vec4(corner * 2.0 - 1.0, 0.0, 1.0);
}`;

export const NOISE = `float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * .1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * f * (f * (f * 6. - 15.) + 10.);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}`;

export const IRON = `// The "iron" colors of a thermal camera, from cold to hot.
vec3 iron(float t) {
  vec3 c = mix(vec3(.014, .018, .066), vec3(.086, .04, .25), smoothstep(0., .13, t));
  c = mix(c, vec3(.38, .047, .46), smoothstep(.12, .28, t));
  c = mix(c, vec3(.71, .11, .36), smoothstep(.27, .43, t));
  c = mix(c, vec3(.95, .33, .13), smoothstep(.42, .58, t));
  c = mix(c, vec3(1., .64, .12), smoothstep(.57, .74, t));
  c = mix(c, vec3(1., .88, .47), smoothstep(.73, .89, t));
  return mix(c, vec3(1., .99, .94), smoothstep(.88, 1., t));
}`;

/** Makes a program that draws one full picture. Gives null if the browser cannot do it. */
export function compile(gl: WebGL2RenderingContext, fragment: string) {
  const program = gl.createProgram();
  for (const [type, source] of [
    [gl.VERTEX_SHADER, VERTEX],
    [gl.FRAGMENT_SHADER, fragment],
  ] as const) {
    const shader = gl.createShader(type);
    if (!shader) return null;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  return gl.getProgramParameter(program, gl.LINK_STATUS) ? program : null;
}
