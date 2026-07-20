const toggle=document.getElementById("togglePassword");

if(toggle){

toggle.addEventListener("click",()=>{

const pass=document.getElementById("password");

if(pass.type==="password"){

pass.type="text";

toggle.innerHTML='<i class="fa-solid fa-eye-slash"></i>';

}

else{

pass.type="password";

toggle.innerHTML='<i class="fa-solid fa-eye"></i>';

}

});

}