from fastapi import FastAPI
from fastapi import HTTPException, Request , Query
from typing import Any, Annotated , Optional , List
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel , EmailStr , Field , field_validator , model_validator
app = FastAPI()

#test problem 01:

@app.get("/")
def home():
    return{"message":"this was created by aaditya"}

@app.get("/ping" , status_code = 200) #we use to depict fixed status code
def check_ping():
    return{"message" : "pong"}

@app.get("/hello/{name}" , status_code = 200)
def greet_name(name : str): #same variable name as in the path we call name as path parameter
    return {"greeting" : f"Hello, {name}"}

#query parameter is the value that we pass in the url after ?
@app.get("/add" , status_code = 200)
def add(a : int | float, b : int | float):
    if type(a) not in (int , float) or type(b) not in (int , float): #by default handled by fastapi if datatypes are mentioned
        raise HTTPException(
            status_code = 422,
            detail = "invalid input,correct format is int/float , int/float"
        )
    return{"sum" : a + b}

@app.get("/square/{n}")
def square(n : int):
    if type(n) not in (int,):
        raise HTTPException(
            status_code = 422,
            detail = "input must be an integer"
        )
    return{"result" : n * n}

@app.post("/echo", status_code = 200)
def echo(request : dict):
    data = request
    return data

@app.get("/health" , status_code = 200)
def check_health():
    return{"status" : "ok"}

# @app.exception_handler(404) #fastapi does this automatically but if u have to do it manually then this is the way
# def not_found(request , exc):
#     return JSONResponse(
#         status_code = 404,
#         content = {"error" : "route not found"}
#     )

#test problem - 02:

class request(BaseModel):
    email : Annotated[EmailStr , Field(title = 'email')]
    age :  Annotated[int , Field(title = 'age')]
    password :  Annotated[str , Field(min_length = 8 , title = 'password' , description = 'set password with at least 8 characters')]
    confirm_password : Annotated[str , Field(min_length = 8 , title = 'confirm password' , description = 'this must match with your password')]

    @field_validator('age')
    @classmethod
    def validate_age(cls , age):
        if age < 18:
            raise ValueError("age must be >= 18")
        return age

    @model_validator(mode = 'after')
    def validate_confirm_password(cls , model):
        if(model.confirm_password != model.password):
            raise ValueError("this string must match with password")
        return model

class product(BaseModel):
    name : Annotated[str , Field(min_length = 1)]
    price : Annotated[float , "enter ur price"]
    tags: list[str] = Field(default_factory=list) #set list as defualt

    @field_validator('price')
    @classmethod
    def validate_price(cls , value):
        if value <= 0:
            raise ValueError("price must be > 0")
        return value

    

@app.post("/register" , status_code = 201)
def register(req : request):
    return{
        'email': req.email,
        'age' : req.age
    }

@app.post("/products", status_code=201)
def products(prod : product):
    return{
        'name' : prod.name,
        'price' : prod.price,
        'tags' : prod.tags
    }
@app.get("/search")
def search(q: str = Query(min_length=1), limit: int = Query(default=10, ge=1, le=50),):
    return{
        'q':q,
        'limit' : limit
    }

@app.exception_handler(RequestValidationError)
def check_request(req : Request , exc : RequestValidationError):
    errors = jsonable_encoder(exc.errors())
    #convert python objects to JSON compatible data types
    for error in errors:
        if error["type"] == "json_invalid":
            return JSONResponse(
                status_code = 400,
                content = {
                   "error":"invalid json format",
                   "details":errors
                }
            )
    return JSONResponse(
        status_code=422,
        content = {
           "error":"request validation failed",
           "details":errors
        }
    )