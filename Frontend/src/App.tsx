import { useState } from 'react';
import { HouseIcon } from './assets/HouseIcon';
import './App.css';

function App() {
  const [count, setCount] = useState(0);

  return (
    <section id='center'>
      <HouseIcon value={count} width={170} height={170} />
      <div>
        <h1>Get started</h1>
        <p>
          Edit <code>src/App.tsx</code> and save to test <code>HMR</code>
        </p>
      </div>
      <button type='button' className='counter' onClick={() => setCount((count) => count + 1)}>
        Count is {count}
      </button>
    </section>
  );
}

export default App;
