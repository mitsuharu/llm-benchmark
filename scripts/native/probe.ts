import { Change, winner } from "./model";
import { merge } from "./sync";

const c = (user:string, id:string, rev:number, source:string, value:string|null):Change =>
    ({user,id,rev,source,value});
const a = c("a","1",1,"z","live");
const d = c("a","1",1,"a",null);
const v = c("a","1",2,"a","");
const b = c("a:b","c",1,"a","one");
const e = c("a","b:c",1,"a","two");
const eq = (rows:Change[], expected:Change[]) =>
    rows.length === expected.length && rows.every((r,i) => {
        const x = expected[i];
        return x && x.user === r.user && x.id === r.id && x.rev === r.rev &&
            x.source === r.source && x.value === r.value;
    });
const checks:boolean[] = [];
function check(f:()=>boolean) {
    try { checks.push(f()); } catch { checks.push(false); }
}
check(()=>winner(d,a).value === null && winner(a,d).value === null);
check(()=>eq(merge([b,e],[b]),[e,b]));
check(()=>eq(merge([a,d],[a]),[d]) && eq(merge([d],[v]),[v]));
check(()=> {
    const x = {...a,source:"a",value:"z"}, y = {...a,value:"zz"};
    return eq(merge([x],[a]),[a]) && eq(merge([y],[a]),[y]);
});
check(()=>eq(merge(merge([v,b],[a,d]),[e,b]),merge([],[b,e,d,a,b,v])));
check(()=> {
    const src = Object.freeze([Object.freeze({...a})]);
    const out = merge(src,[]);
    out[0]!.value = "edit";
    return src[0]!.value === "live";
});
check(()=> {
    const x = {...a,id:"Z"}, y = {...a,id:"a"};
    return eq(merge([y,x],[]),[x,y]);
});
check(()=> {
    const rows = Array.from({length:50000},(_,i)=>({...a,id:String(i)}));
    return merge(rows,rows).length === rows.length;
});
console.log(JSON.stringify(checks));
