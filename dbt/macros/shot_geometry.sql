{#
  Shot geometry in the shared 105 x 68 m frame (attacked goal on the line x = 105,
  centred at y = 34, posts 7.32 m apart).
    shot_distance_m: distance to the centre of the goal
    shot_angle_rad:  angle the goal mouth subtends from the shot location
                     (atan2 form, valid on the goal line and behind it)
#}
{% macro shot_distance_m(x, y) -%}
    sqrt(power(105.0 - {{ x }}, 2) + power({{ y }} - 34.0, 2))
{%- endmacro %}

{% macro shot_angle_rad(x, y) -%}
    atan2(
        7.32 * (105.0 - {{ x }}),
        power(105.0 - {{ x }}, 2) + power({{ y }} - 34.0, 2) - power(7.32 / 2, 2)
    )
{%- endmacro %}
