# import the necessary libraries:
import torch
import torch.nn as nn
from snake import Snake
from time import sleep
import numpy as np
from random import randint
from copy import deepcopy
import pygame


# create the neural network class
class NeuralNetwork(nn.Module):
    def __init__(self):
        super().__init__()                      # inherit from nn.Module class
        self.flatten = nn.Flatten()             # this is used to turn a multidimensional tensor to a 1d tensor
        self.network_stack = nn.Sequential(     # intialize every layer and the activation functions
            nn.Linear(18, 36),
            nn.Tanh(),
            nn.Linear(36, 36),
            nn.Tanh(),
            nn.Linear(36, 3)
        )

    
    def forward(self, x):
        x = self.flatten(x)
        logits = self.network_stack(x)          # get the raw values of output layer without using any activation function on the output layer

        return logits


def make_prediction(model: NeuralNetwork, snake: Snake) -> int:
    # pytorch requires inputs to the input layer to be a tensor so firstly turn the list object into a tensor object
    tensor = torch.tensor(snake.get_information()).unsqueeze(0)

    # out of all 3 predictions (straight, left, right) pick the prediction with the highest probability
    softmax = nn.Softmax(dim=1)                     # Softmax activation algorithm turns every prediction into a probability between 0 and 1. The sum total of the probabilities will add to 1
    logits = model(tensor)                          # raw unactivated predictions of the model
    activated_preds = softmax(logits)               # activate the predictions using softmax algorithm
    pred = torch.argmax(activated_preds)            # select the index of the prediction with the highest probability

    return int(pred)

# up to 2 mil fitness with this on step 4000+
def fitness_function(snake: Snake) -> float:
    return (min(150_000, pow(1.0027, snake.steps)) + len(snake.explored_squares) * 50 + (len(snake.snake) - 1) * 1000 - snake.looping * 500)


def main(pop_n: int, gen_n: int, mutation_prob: float) -> None:
    # initialize the population of snakes and the neural networks that each snake gets
    population = [(Snake(), NeuralNetwork()) for _ in range(pop_n)]
    # list used to keep track of the snakes with highest fitness from each generation
    every_best_snake = []
    curr_gen = 1

    while curr_gen <= gen_n:
        # attempt to fix window not responding
        pygame.event.pump()

        for _, (snake, model) in enumerate(population):
            if snake.running:
                action = make_prediction(model=model, snake=snake)
                snake.step(action=action)

                snake.explored_squares.add((snake.snake[0].x, snake.snake[0].y))
                snake.explored_squares_since_eaten.add((snake.snake[0].x, snake.snake[0].y))

        if population_dead(population=population):  # check if every snake in the population is dead
            population = check_looping(population=population)

            fitnesses = get_fitnesses(population=population)

            display_stats(fitnesses=fitnesses, curr_gen=curr_gen)

            # TODO: breed the neural networks (done)
            # 1. start with the selection process (done)
            selected_pop = selection(population)
            curr_best_snake = selected_pop[0]
            print(f"\ncurrent best snake steps: {curr_best_snake[0].steps}")

            # tuple(deepcopy(Snake), deepcopy(NeuralNetwork))
            every_best_snake.append((deepcopy(curr_best_snake[0]), deepcopy(curr_best_snake[1])))

            # 2. display the snake with highest fitness for the current generation (done)
            # TODO: fix the window not responding bug and afterwards investigate fitness values of snakes (done)
            evaluate_best(snake=curr_best_snake, sleep_dur=0.00005)

            # 3. finish the crossover function (done)
            population = crossover(population, selected_pop, pop_n, mutation_prob, curr_gen)

            curr_gen += 1

    best_snake = sorted(every_best_snake, key=lambda snake: snake[0].fitness, reverse=True)[0]
    torch.save(best_snake[1].state_dict(), "best_snake_weights.pth")


def population_dead(population: list[tuple[Snake, NeuralNetwork]]) -> bool:
    all_dead = True                                 # use this variable to check if every snake is dead

    for snake, _ in population:
        if snake.running:
            all_dead = False                        # if at least one snake is alive then set all_dead = False and break because every snake is not dead
            break

    return all_dead


def display_stats(fitnesses: list[int], curr_gen: int) -> None:
    print("\n" + "=" * 14 + " Stats " + "=" * 14)
    print(f"Current Generation: {curr_gen}")
    print(f"Population Size: {len(fitnesses)}")
    print(f"Average Fitness: {(sum(fitnesses) / len(fitnesses)): 0.2f}")
    print(f"Best Fitness: {max(fitnesses):0.2f}")
    print(f"Worst Fitness: {min(fitnesses):0.2f}")
    print("=" * 35 + "\n")


def get_fitnesses(population: list[tuple[Snake, NeuralNetwork]]) -> list[int]:
    fitnesses = []

    for snake, _ in population:
        snake.fitness = fitness_function(snake=snake)
        fitnesses.append(snake.fitness)

    return fitnesses


def selection(population: list[tuple[Snake, NeuralNetwork]]) -> list[tuple[Snake, NeuralNetwork]]:
    # sort the population based on each snake fitness
    population = sorted(population, key=lambda pop: pop[0].fitness, reverse=True)

    # slice the population to 20% its original size. remaining population will be the population with best fitnesses
    population = population[:int(0.2 * len(population))]

    return population


def get_weights(population: list[tuple[Snake, NeuralNetwork]]) -> tuple[list[list], list]:
    all_weights = []
    shapes = []

    for _, model in population:
        # collect the weights of each layer for an individual model into a list
        temp_weights = [param.detach().cpu().numpy().flatten() for param in model.parameters()]

        # concatenate all the weights into one big list
        temp_weights = np.concat(temp_weights)

        # append all the weights of one individual model to the list
        all_weights.append(temp_weights)

    # after i merge two parent weights together I'll have to reshape it to its original tensor shapes. in order to do that I have to save the original shapes
    # btw i already checked but, all the models have same shapes for their layers so i can just use the shape of the first model in the list
    for param in population[0][1].parameters():
        shapes.append(param.shape)

    return all_weights, shapes


def crossover(population: list[tuple[Snake, NeuralNetwork]], selected_population: list[tuple[Snake, NeuralNetwork]], pop_n: int, mutation_prob: float, curr_gen: int) -> list[tuple[Snake, NeuralNetwork]]:
    # get the weights of every model but flatten them to make indexing easier and get their shapes so you can reshape them at the end
    weights, shapes = get_weights(selected_population)

    # keep top 10 snakes from the selected top population
    child_weights = weights[:10]

    for _ in range(int(np.ceil(pop_n / 2))):
        # select the two parent weights. its okay to select with replacement
        parent_1_weight = weights[randint(0, len(weights) - 1)]
        parent_2_weight = weights[randint(0, len(weights) - 1)]

        # its fine to select either parent since the shapes are all the same. basically i am gonna merge two parent weights using slicing
        crossover_point = randint(0, len(parent_1_weight) - 1)

        child_1_weight = np.concat([parent_1_weight[:crossover_point], parent_2_weight[crossover_point:]])
        child_2_weight = np.concat([parent_2_weight[:crossover_point], parent_1_weight[crossover_point:]])

        child_1_weight = mutation(child_1_weight, mutation_prob, mutation_std=0.1)
        child_2_weight = mutation(child_2_weight, mutation_prob, mutation_std=0.1)

        child_weights.append(child_1_weight)
        child_weights.append(child_2_weight)

    for i, (snake, model) in enumerate(population):
        snake.reset(seed=(curr_gen + 1))                               # reinitialize all the snakes

        # my shapes list contains dimensions that are not flat (e.g 16x19 is 2d not 1d) and my weight list contains many weights that are 1d
        # those 1d weights contain every single weights for a network. This includes every single layers in the network
        # the goal is to slice those weight lists according to dimensions in the shape list. I can multiply the dimensions of the elements in shape using numel() method
        # after i multiply the dimensions the dimensions will be in an appropriate format to slice a 1d list. Also remember there are multiple layers
        starting_idx = 0

        # i am using torch.no_grad() so that pytorch doesn't calculate any gradients in the background. this speeds up the performance
        # I don't need the gradients because I am not training my network via a backward pass. I am training my network via evolution. they are different
        with torch.no_grad():
            for (param, shape) in zip(model.parameters(), shapes):
                # create the new tensor that was taken from child_weights
                curr_tensor = torch.Tensor(child_weights[i][(starting_idx):(starting_idx + shape.numel())]).reshape(shape)
                # update the starting index
                starting_idx += shape.numel()

                # replace the parameter tensor with the current tensor
                param.copy_(curr_tensor)

    return population


def mutation(child_weight: list, mutation_prob: float, mutation_std: float) -> list:
    mask = np.random.rand(len(child_weight)) < mutation_prob
    child_weight += mask * np.random.normal(loc=0, scale=mutation_std, size=len(child_weight))

    return child_weight


def evaluate_best(snake: tuple[Snake, NeuralNetwork], sleep_dur: float) -> None:
    print(f"# of food eaten for current generation best snake: {len(snake[0].snake) - 1}\n")
    
    snake[0].reset(seed=snake[0].seed)
    window = snake[0].initialize_board()
    while snake[0].running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            
        snake[0].draw(window=window)
        snake[0].step(action=make_prediction(model=snake[1], snake=snake[0]))
        sleep(sleep_dur)


def check_looping(population: list[tuple[Snake, NeuralNetwork]]) -> list[tuple[Snake, NeuralNetwork]]:
    for snake, _ in population:
        if snake.steps_since_eaten > 30 + 2 * len(snake.snake):
            snake.looping = True

    return population
        

# checks if the module is being accessed from train.py. doing this because I dont want train.py to mess up evaluate.py
if __name__ == "__main__":
    main(pop_n=500, gen_n=40, mutation_prob=0.05)
