const {test}=require('node:test');
const assert=require('node:assert/strict');
const {analyseFrame}=require('../../frontend/assets/hardware_test.js');
function image(value){
  const data=new Uint8ClampedArray(240*240*4);
  for(let i=0;i<data.length;i+=4){
    data.fill(value(i/4),i,i+3);
    data[i+3]=255;
  }
  return analyseFrame({data,width:240,height:240});
}
test("dark scene",()=>assert.match(image(()=>10).hint,/tối/));
test("overexposed scene",()=>assert.match(image(()=>250).hint,/sáng/));
test("low contrast",()=>assert.equal(image(()=>127).detail,0));
test("clear edges",()=>assert.match(image(i=>i%20<10?180:40).hint,/Có chi tiết/));
