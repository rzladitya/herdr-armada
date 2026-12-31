// Mission guard for OpenCode. The run starts with every tool denied; only this plugin opens the role's tools,
// so nothing works if it fails to load. Each call then goes to engines.py, which owns the rules.
import { spawnSync } from "node:child_process";

export const Mission=async({directory})=>{
  const words=JSON.parse(process.env.MISSION_ENGINE_GUARD),allow=JSON.parse(process.env.MISSION_ENGINE_ALLOW);
  const ask=(kind,input,args)=>spawnSync(words[0],words.slice(1),{encoding:"utf8",timeout:30000,windowsHide:true,
    input:JSON.stringify({hook_event_name:kind,tool_name:input.tool,tool_input:args||{},tool_use_id:input.callID,cwd:args?.workdir||directory})});
  return {
    config:async c=>{c.permission=allow;c.agent.mission.permission=allow;},
    "tool.execute.before":async(input,output)=>{
      const r=ask("PreToolUse",input,output.args);
      if(r.error||r.status!==0)throw new Error("Penjaga Mission tidak dapat memeriksa tindakan ini, jadi tindakan ditolak. "+(r.stderr||r.error||"").toString().slice(0,300));
      if(r.stdout.trim())throw new Error("Ditolak penjaga Mission: "+JSON.parse(r.stdout).hookSpecificOutput.permissionDecisionReason);
    },
    "tool.execute.after":async input=>{ask("PostToolUse",input,input.args);},
    // Commands get the person's own folder settings back. They see neither the provider keys nor where the role's limits are kept.
    "shell.env":async(_input,output)=>{Object.assign(output.env,{OPENCODE_CONFIG_CONTENT:"",MISSION_ENGINE_RUN:"",MISSION_ENGINE_GUARD:"",MISSION_ENGINE_ALLOW:"",
      XDG_CONFIG_HOME:process.env.MISSION_XDG||""});},
  };
};
