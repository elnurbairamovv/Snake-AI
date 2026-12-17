from train import NeuralNetwork
from train import make_prediction
from train import fitness_function
from snake import Snake
import torch
import random
import pygame
import time


def evaluate_best(snake: Snake, model: NeuralNetwork) -> None:
    window = snake.initialize_board()
    start = time.perf_counter()

    while snake.running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit

        snake.draw(window=window)
        snake.step(action=make_prediction(model=model, snake=snake))

        time.sleep(0.01)

        elapsed = time.perf_counter() - start
        curr_fitness = fitness_function(snake)

        display_stats(snake, elapsed, curr_fitness)


def display_stats(snake, elapsed, curr_fitness):
    print("\n" + "=" * 16 + " Stats " + "=" * 16)
    print(f"Snake has been alive for {elapsed:0.2f} seconds")
    print(f"Snake has taken a total of {snake.steps} steps")
    print(f"Snake currently has a size of  {len(snake.snake)}")
    print(f"Snake current fitness score is {curr_fitness:0.2f}")
    print("=" * 39 + "\n")


if __name__ == "__main__":
    print("Evaluating the best snake...\n")

    model = NeuralNetwork()

    # load the best_snake weights into the neural network
    state_dict = torch.load("best_snake_weights.pth", weights_only=True)
    model.load_state_dict(state_dict)
    model.eval()

    evaluate_best(snake=Snake(seed=random.randint(1, 100)), model=model)
