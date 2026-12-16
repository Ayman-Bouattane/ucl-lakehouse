{#
  Provider pitch coordinates -> the shared 105 x 68 m frame (attacked goal at x = 105).

  Provider grids are not proportional to metres: Opta (ESPN) puts the penalty spot at 88.5/100
  and the posts at 45.2-54.8/100, so a straight rescale makes the goal 6.5 m wide instead of
  7.32 m and every shot look farther out. Each axis is therefore mapped piecewise-linearly
  between pitch landmarks (goal line, six-yard line, penalty spot, box edge, halfway line;
  box sides, six-yard sides, posts, centre), which land exactly on their real positions.

  Landmarks per provider: mplsoccer soccer/dimensions.py (opta_dims, wyscout_dims,
  statsbomb_dims). The Opta ones are also visible in ESPN's own data (all penalties at
  x = 88.5, "outside the box" stops at x = 83, "centre of the box" at x = 94.2).
  Real pitch: IFAB Laws of the Game, Law 1.
#}

{% macro _pitch_landmarks() %}{{ return({
    'metric':    {'x': [0, 5.5, 11, 16.5, 52.5, 88.5, 94, 99.5, 105],
                  'y': [0, 13.84, 24.84, 30.34, 34, 37.66, 43.16, 54.16, 68]},
    'opta':      {'x': [0, 5.8, 11.5, 17, 50, 83, 88.5, 94.2, 100],
                  'y': [0, 21.1, 36.8, 45.2, 50, 54.8, 63.2, 78.9, 100]},
    'wyscout':   {'x': [0, 6, 10, 16, 50, 84, 90, 94, 100],
                  'y': [0, 19, 37, 44, 50, 56, 63, 81, 100]},
    'statsbomb': {'x': [0, 6, 12, 18, 60, 102, 108, 114, 120],
                  'y': [0, 18, 30, 36, 40, 44, 50, 62, 80]},
}) }}{% endmacro %}

{% macro _piecewise_linear(expr, src, dst) -%}
    case
    {%- for i in range(src | length - 1) %}
        when {{ expr }} <= {{ src[i + 1] }}
            then {{ dst[i] }} + ({{ expr }} - {{ src[i] }}) * {{ (dst[i + 1] - dst[i]) / (src[i + 1] - src[i]) }}
    {%- endfor %}
        else {{ dst[-1] }}
    end
{%- endmacro %}

{#- Provider x / y (inputs outside the pitch are clamped to it) -> metres. -#}
{% macro pitch_x_m(expr, provider) -%}
    {%- set lm = _pitch_landmarks() -%}
    {%- set src = lm[provider]['x'] -%}
    {%- set clamped = 'least(greatest(' ~ expr ~ ', 0), ' ~ src[-1] ~ ')' -%}
    {{ _piecewise_linear(clamped, src, lm['metric']['x']) }}
{%- endmacro %}

{% macro pitch_y_m(expr, provider) -%}
    {%- set lm = _pitch_landmarks() -%}
    {%- set src = lm[provider]['y'] -%}
    {%- set clamped = 'least(greatest(' ~ expr ~ ', 0), ' ~ src[-1] ~ ')' -%}
    {{ _piecewise_linear(clamped, src, lm['metric']['y']) }}
{%- endmacro %}
