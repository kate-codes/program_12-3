import React from 'react';

export interface HouseIconProps {
  /** Three-digit floating point value rendered where the door used to be, e.g. a relevance score. */
  value: number;
  width?: number | string;
  height?: number | string;
  roofColor?: string;
  wallColorStart?: string;
  wallColorEnd?: string;
  windowColor?: string;
  valueColor?: string;
  className?: string;
}

/**
 * House icon adapted from the public domain Open Clip Art Library "house" SVG, https://commons.wikimedia.org/wiki/File:House.svg
 * with the door (and its knob) removed and replaced by a numeric value.
 */
export const HouseIcon: React.FC<HouseIconProps> = ({
  value,
  width = 200,
  height = 200,
  roofColor = '#4c4c4c',
  wallColorStart = '#c9c9c9',
  wallColorEnd = '#ffffff',
  windowColor = '#aa0000',
  valueColor = '#333333',
  className,
}) => {
  const gradientId = React.useId();
  const displayValue = value.toPrecision(3);

  return (
    <svg
      xmlns='http://www.w3.org/2000/svg'
      width={width}
      height={height}
      viewBox='0 0 388.94202 390.87262'
      className={className}
    >
      <defs>
        <linearGradient id={gradientId} x1='0%' y1='0%' x2='0%' y2='100%'>
          <stop offset='0' stopColor={wallColorEnd} stopOpacity={1} />
          <stop offset='1' stopColor={wallColorStart} stopOpacity={1} />
        </linearGradient>
      </defs>
      <g transform='translate(-174.44281,-290.73693)'>
        <g>
          {/* main wall body */}
          <path
            d='M 520.45976,487.65963 L 368.91383,336.00195 L 217.3679,487.65963 L 217.3679,667.48073 C 217.3679,669.2256 217.73362,670.88558 218.37374,672.39814 C 219.01386,673.9107 219.91165,675.27717 221.05596,676.42149 C 222.20028,677.56579 223.56675,678.46359 225.07931,679.10371 C 226.59187,679.74384 228.25181,680.10955 229.99673,680.10955 L 368.91383,680.10955 L 507.83093,680.10955 C 509.57581,680.10955 511.23579,679.74384 512.74835,679.10371 C 514.26092,678.46359 515.62739,677.56579 516.77169,676.42149 C 517.91601,675.27717 518.8138,673.9107 519.45393,672.39814 C 520.09405,670.88558 520.45976,669.2256 520.45976,667.48073 L 520.45976,487.65963 z '
            fill={`url(#${gradientId})`}
          />
          {/* roof overhang highlight */}
          <path
            d='M 527.61237,441.83822 L 382.21321,296.21555 C 380.42256,294.42579 378.25488,293.01193 375.95468,292.08045 C 373.65447,291.14896 371.22173,290.69982 368.69031,290.73933 C 366.25566,290.77395 363.85129,291.26211 361.64946,292.1922 C 359.44764,293.1223 357.44841,294.49431 355.72621,296.21555 L 210.21529,441.83822 L 210.21529,494.81225 L 368.91383,336.00195 L 527.61237,494.81225 L 527.61237,441.83822 z '
            fill='#f2f2f2'
          />
          {/* roof underside */}
          <path
            d='M 520.45976,434.68561 L 382.21321,296.21555 C 380.42256,294.42579 378.25488,293.01193 375.95468,292.08045 C 373.65447,291.14896 371.22173,290.69982 368.69031,290.73933 C 366.25566,290.77395 363.85129,291.26211 361.64946,292.1922 C 359.44764,293.1223 357.44841,294.49431 355.72621,296.21555 L 217.3679,434.68561 L 217.3679,487.65963 L 368.91383,336.00195 L 520.45976,487.65963 L 520.45976,434.68561 z '
            fill='#b3b3b3'
          />
          {/* window */}
          <path
            d='M 229.98466,315.98436 C 228.23975,315.98436 226.6071,316.37737 225.09454,317.01749 C 223.58198,317.65761 222.20966,318.52487 221.06535,319.66918 C 219.92104,320.81349 219.01933,322.18582 218.37922,323.69837 C 217.73911,325.21093 217.38054,326.87804 217.38054,328.62293 L 217.38054,487.65535 L 284.43037,420.53664 L 284.43037,328.62293 C 284.43037,326.87804 284.07179,325.21094 283.43168,323.69837 C 282.79156,322.1858 281.88985,320.81349 280.74555,319.66918 C 279.60124,318.52487 278.22894,317.65761 276.71637,317.01749 C 275.2038,316.37737 273.53668,315.98437 271.7918,315.98436 L 229.98466,315.98436 z '
            fill={windowColor}
          />
          {/* roof outline */}
          <path
            d='M 368.69031,290.73933 C 363.82106,290.80861 359.17057,292.77306 355.72621,296.21555 L 179.92845,472.12506 C 172.61426,479.43924 172.61426,491.29788 179.92845,498.61206 C 187.24265,505.92625 199.10127,505.92625 206.41547,498.61206 L 368.91383,336.00195 L 531.4122,498.61206 C 538.72638,505.92625 550.58502,505.92625 557.8992,498.61206 C 565.21339,491.29788 565.21339,479.43924 557.8992,472.12506 L 382.21321,296.21555 C 378.63193,292.63602 373.75314,290.6603 368.69031,290.73933 L 368.69031,290.73933 z '
            fill={roofColor}
          />
          {/* value, centered in the former door opening */}
          <text
            x={368.91383}
            y={583.88459}
            textAnchor='middle'
            dominantBaseline='central'
            fontSize={60}
            fontFamily='sans-serif'
            fontWeight='bold'
            fill={valueColor}
          >
            {displayValue}
          </text>
        </g>
      </g>
    </svg>
  );
};

export default HouseIcon;
