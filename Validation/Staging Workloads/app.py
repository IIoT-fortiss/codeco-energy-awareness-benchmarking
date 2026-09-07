from flask import Flask, jsonify
import random

app = Flask(__name__)

def generate_random_matrix(rows, cols):
    return [[random.random() for _ in range(cols)] for _ in range(rows)]

def multiply_matrices(matrix1, matrix2):
    # Get the dimensions of the matrices
    rows1, cols1 = len(matrix1), len(matrix1[0])
    rows2, cols2 = len(matrix2), len(matrix2[0])
    
    # Check if the matrices can be multiplied
    if cols1 != rows2:
        raise ValueError("Incompatible dimensions for matrix multiplication")

    # Initialize the result matrix with zeros
    result = [[0 for _ in range(cols2)] for _ in range(rows1)]
    
    # Perform matrix multiplication
    for i in range(rows1):
        for j in range(cols2):
            for k in range(cols1):
                result[i][j] += matrix1[i][k] * matrix2[k][j]

    return result

@app.route('/multiply', methods=['GET'])
def multiply_matrices_route():
    # Generate random dimensions for the matrices (up to 3x3)
    rows1, cols1 = random.randint(1, 3), random.randint(1, 3)
    rows2, cols2 = cols1, random.randint(1, 3)  # Set rows2 equal to cols1 for compatibility

    # Generate random values for the matrices
    matrix1 = generate_random_matrix(rows1, cols1)
    matrix2 = generate_random_matrix(rows2, cols2)

    # Multiply the matrices
    try:
        result = multiply_matrices(matrix1, matrix2)
    except ValueError as e:
        return str(e), 400

    response = {
        'matrix1': matrix1,
        'matrix2': matrix2,
        'result': result
    }

    return jsonify(response)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
