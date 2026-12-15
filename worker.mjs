import manifest from './dist/manifest.json';
import {handle} from './handler.mjs';
export default {fetch(request,env){return handle(request,env,manifest)}};
